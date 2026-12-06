// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include <string>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/check.h"
#include "base/files/file.h"
#include "base/files/file_enumerator.h"
#include "base/files/file_path.h"
#include "base/files/file_util.h"
#include "base/files/memory_mapped_file.h"
#include "base/files/important_file_writer.h"
#include "base/files/scoped_temp_dir.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/values.h"

int main() {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  const std::string input = R"({"message":"雪☃","values":[1,true,{"x":"ok"}]})";
  auto parsed = base::JSONReader::Read(input, base::JSON_PARSE_RFC);
  CHECK(parsed && parsed->is_dict());
  CHECK_EQ(*parsed->GetDict().FindString("message"), "雪☃");
  CHECK(!base::JSONReader::Read("{bad", base::JSON_PARSE_RFC));
  auto encoded = base::WriteJson(*parsed);
  CHECK(encoded);
  auto roundtrip = base::JSONReader::Read(*encoded, base::JSON_PARSE_RFC);
  CHECK(roundtrip && *roundtrip == *parsed);

  base::ScopedTempDir temp;
  CHECK(temp.CreateUniqueTempDir());
  const base::FilePath path = temp.GetPath().AppendASCII("data.json");
  CHECK(base::WriteFile(path, *encoded));
  std::string contents;
  CHECK(base::ReadFileToString(path, &contents));
  CHECK_EQ(contents, *encoded);
  CHECK(!base::ReadFileToStringWithMaxSize(path, &contents, 4));
  CHECK_EQ(contents.size(), 4u);
  base::File file(path, base::File::FLAG_OPEN | base::File::FLAG_READ);
  CHECK(file.IsValid());
  CHECK_EQ(file.GetLength(), static_cast<int64_t>(encoded->size()));
  base::FileEnumerator files(temp.GetPath(), false, base::FileEnumerator::FILES);
  CHECK_EQ(files.Next(), path);
  CHECK(files.Next().empty());
  base::MemoryMappedFile mapped;
  CHECK(mapped.Initialize(path));
  CHECK_EQ(mapped.bytes().size(), encoded->size());
  CHECK_EQ(std::string(reinterpret_cast<const char*>(mapped.bytes().data()),
                       mapped.bytes().size()), *encoded);
  CHECK(base::ImportantFileWriter::WriteFileAtomically(path, "updated"));
  CHECK(base::ReadFileToString(path, &contents));
  CHECK_EQ(contents, "updated");
  return 0;
}
