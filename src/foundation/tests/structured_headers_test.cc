// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// Runs the IETF HTTP WG structured-field-tests corpus (RFC 8941/9651 test
// vectors, pinned in structured_headers_data/) against net::structured_headers.
// For each record: must_fail => parsing must fail; can_fail => either outcome;
// otherwise parsing must succeed and re-serializing must produce `canonical`
// (or the joined `raw`). The `expected` structure is NOT compared directly; the
// round trip is the oracle. Types the retained QUICHE version lacks (date,
// display string) are listed and skipped. Usage: structured_headers_test DATA_DIR

#include <iostream>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "base/at_exit.h"
#include "base/command_line.h"
#include "base/files/file_enumerator.h"
#include "base/files/file_path.h"
#include "base/files/file_util.h"
#include "base/json/json_reader.h"
#include "base/values.h"
#include "foundation/allocator/foundation_allocator.h"
#include "net/http/structured_headers.h"

namespace sh = net::structured_headers;

// Cases where the retained QUICHE parser accepts input the corpus says must be
// rejected (RFC 8941 section 4.2.7/4.2.4). The test passes only if exactly these
// fail, so both a new regression and an upstream fix show up as a failure.
static const std::set<std::string> kKnownDeviations = {
    "binary.json: bad padding dot",
    "binary.json: all whitespace",
    "number.json: decimal with zero fractional digits",
};

static std::string Join(const base::ListValue& raw) {
  std::string out;
  for (const auto& v : raw) {
    if (!out.empty()) out += ", ";
    out += v.GetString();
  }
  return out;
}

// Returns the re-serialized form if parsing succeeded; nullopt on parse
// failure. *serialize_failed is set when parsing worked but serializing did not.
static std::optional<std::string> RoundTrip(const std::string& type,
                                            const std::string& input,
                                            bool* serialize_failed) {
  *serialize_failed = false;
  std::optional<std::string> out;
  if (type == "item") {
    auto parsed = sh::ParseItem(input);
    if (!parsed) return std::nullopt;
    out = sh::SerializeItem(*parsed);
  } else if (type == "list") {
    auto parsed = sh::ParseList(input);
    if (!parsed) return std::nullopt;
    out = sh::SerializeList(*parsed);
    if (!out && parsed->empty()) out = "";
  } else {
    auto parsed = sh::ParseDictionary(input);
    if (!parsed) return std::nullopt;
    out = sh::SerializeDictionary(*parsed);
    if (!out && parsed->empty()) out = "";
  }
  if (!out) {
    *serialize_failed = true;
    return std::string();
  }
  return out;
}

int main(int argc, char** argv) {
  base::AtExitManager at_exit;
  foundation::InitializeAllocator();
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  if (args.size() != 1u) {
    std::cerr << "usage: structured_headers_test DATA_DIR\n";
    return 2;
  }
  const std::set<std::string> skipped_files = {"date.json", "display-string.json"};
  base::FileEnumerator e(base::FilePath(args[0]), false, base::FileEnumerator::FILES,
                         "*.json");
  std::vector<base::FilePath> files;
  for (auto p = e.Next(); !p.empty(); p = e.Next()) files.push_back(p);
  std::set<std::string> seen_known;
  int pass = 0, fail = 0, may_fail_failed = 0, skipped = 0, known = 0;
  for (const auto& path : files) {
    std::string name = path.BaseName().value();
    std::string text;
    if (!base::ReadFileToString(path, &text)) {
      std::cerr << "cannot read " << name << "\n";
      return 2;
    }
    auto json = base::JSONReader::ReadAndReturnValueWithError(text, base::JSON_PARSE_RFC);
    if (!json.has_value() || !json->is_list()) {
      std::cerr << "bad json " << name << "\n";
      return 2;
    }
    if (skipped_files.count(name)) {
      skipped += json->GetList().size();
      std::cout << "SKIP " << name << " (" << json->GetList().size()
                << " cases; type not in retained QUICHE)\n";
      continue;
    }
    int file_pass = 0, file_fail = 0;
    for (const auto& rec : json->GetList()) {
      const auto& d = rec.GetDict();
      std::string label = name + ": " + *d.FindString("name");
      std::string type = *d.FindString("header_type");
      std::string input = Join(*d.FindList("raw"));
      bool must_fail = d.FindBool("must_fail").value_or(false);
      bool can_fail = d.FindBool("can_fail").value_or(false);
      bool ser_failed = false;
      auto out = RoundTrip(type, input, &ser_failed);
      bool ok;
      std::string why;
      if (must_fail) {
        ok = !out.has_value();
        why = "parsed but must fail";
      } else if (!out.has_value()) {
        ok = can_fail;
        why = "parse failed";
        if (can_fail) ++may_fail_failed;
      } else if (ser_failed) {
        ok = false;
        why = "serialize failed";
      } else {
        std::string want = input;
        if (const auto* canon = d.FindList("canonical")) {
          want = canon->empty() ? "" : (*canon)[0].GetString();
        }
        ok = *out == want;
        why = "got [" + *out + "] want [" + want + "]";
      }
      bool is_known = kKnownDeviations.count(label) > 0;
      if (is_known && !ok) {
        ++known;
        ++file_fail;
        std::cout << "KNOWN-DEVIATION " << label << ": " << why << "\n";
        seen_known.insert(label);
      } else if (is_known && ok) {
        ++fail;
        std::cout << "FAIL " << label << ": known deviation now passes; update the list\n";
      } else if (ok) {
        ++pass;
        ++file_pass;
      } else {
        ++fail;
        ++file_fail;
        std::cout << "FAIL " << label << ": " << why << "\n";
      }
    }
    std::cout << "FILE " << name << " pass=" << file_pass << " fail=" << file_fail << "\n";
  }
  std::cout << "TOTAL pass=" << pass << " fail=" << fail << " skipped=" << skipped
            << " known_deviations=" << known << " can_fail_but_failed=" << may_fail_failed << "\n";
  return fail == 0 ? 0 : 1;
}
