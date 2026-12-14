// Behavior that needs ICU: IDN hosts, legacy charsets, file names from
// Content-Disposition, and the realm of HTTP authentication challenges. Only
// exported APIs are used, so that the component (Debug) build links too.

#include <clocale>
#include <cstdio>
#include <memory>
#include <string>

#include "base/at_exit.h"
#include "base/strings/utf_string_conversions.h"
#include "foundation/allocator/foundation_allocator.h"
#include "net/base/filename_util.h"
#include "net/base/net_errors.h"
#include "net/base/network_anonymization_key.h"
#include "net/http/http_auth.h"
#include "net/http/http_auth_handler.h"
#include "net/http/http_auth_handler_basic.h"
#include "net/http/http_auth_handler_digest.h"
#include "net/log/net_log_with_source.h"
#include "net/ssl/ssl_info.h"
#include "url/gurl.h"
#include "url/scheme_host_port.h"

namespace {

int failures = 0;

void Check(bool ok, const char* what) {
  if (!ok) {
    std::fprintf(stderr, "FAILED: %s\n", what);
    ++failures;
  }
}

// Creates a handler for |challenge| and returns its realm, or "<rejected>".
std::string Realm(net::HttpAuthHandlerFactory& factory, const char* challenge) {
  std::unique_ptr<net::HttpAuthHandler> handler;
  int rv = factory.CreateAuthHandlerFromString(
      challenge, net::HttpAuth::AUTH_SERVER, net::SSLInfo(),
      net::NetworkAnonymizationKey(),
      url::SchemeHostPort(GURL("https://example.com/")), net::NetLogWithSource(),
      nullptr, &handler);
  return rv == net::OK && handler ? handler->realm() : "<rejected>";
}

std::string FileName(const char* disposition, const char* referrer_charset) {
  return base::UTF16ToUTF8(net::GetSuggestedFilename(
      GURL("https://example.com/from-url"), disposition, referrer_charset, "",
      "", "fallback"));
}

}  // namespace

int main() {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  // Linux file name conversion goes through the process locale.
  std::setlocale(LC_ALL, "C.UTF-8");

  Check(GURL("https://münchen.de/x").possibly_invalid_spec() ==
            "https://xn--mnchen-3ya.de/x",
        "Latin IDN host");
  Check(GURL("https://例子.测试/").possibly_invalid_spec() ==
            "https://xn--fsqu00a.xn--0zwm56d/",
        "Chinese IDN host");
  Check(GURL("https://ＥＸＡＭＰＬＥ.com/").possibly_invalid_spec() ==
            "https://example.com/",
        "full-width host is mapped");
  Check(!GURL("https://a\xE2\x80\x8D.com/").is_valid(),
        "host with a disallowed joiner is rejected");

  Check(FileName("attachment; filename*=UTF-8''%E4%B8%AD.txt", "") == "中.txt",
        "RFC 5987 file name");
  Check(FileName("attachment; filename=\"\xD6\xD0.txt\"", "gbk") == "中.txt",
        "raw GBK file name with a referrer charset");
  Check(FileName("attachment; filename=\"=?gbk?B?1tAudHh0?=\"", "") == "中.txt",
        "RFC 2047 file name");

  net::HttpAuthHandlerBasic::Factory basic;
  Check(Realm(basic, "Basic") == "", "Basic without a realm");
  Check(Realm(basic, "Basic realm=\"x\"") == "x", "Basic with a realm");
  Check(Realm(basic, "Basic realm=\"caf\xE9\"") == "café",
        "Basic with a Latin-1 realm");
  net::HttpAuthHandlerDigest::Factory digest;
  Check(Realm(digest, "Digest realm=\"x\", nonce=\"y\"") == "x",
        "Digest with a realm");

  if (failures)
    return 1;
  std::puts("icu_test passed");
  return 0;
}
