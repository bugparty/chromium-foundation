// Uses the ICU inside Foundation directly. This only compiles and links if the CMake
// package exports ICU's include paths and definitions: without them the compiler picks up
// the sysroot's older ICU headers, and the versioned symbol names do not exist.
#include <cstdio>
#include <memory>

#include "unicode/coll.h"
#include "unicode/unistr.h"
#include "unicode/uvernum.h"

int main() {
  // Common library.
  icu::UnicodeString text = icu::UnicodeString::fromUTF8("straße");
  text.toUpper(icu::Locale::getRoot());
  const bool upper = text == icu::UnicodeString::fromUTF8("STRASSE");

  // i18n library and the statically linked data: Swedish sorts "ö" after "z".
  UErrorCode status = U_ZERO_ERROR;
  std::unique_ptr<icu::Collator> collator(
      icu::Collator::createInstance(icu::Locale("sv"), status));
  const bool swedish =
      U_SUCCESS(status) &&
      collator->compare(icu::UnicodeString::fromUTF8("ö"),
                        icu::UnicodeString::fromUTF8("z"), status) == UCOL_GREATER;

  std::printf("ICU %s: uppercase %s, collation %s\n", U_ICU_VERSION,
              upper ? "ok" : "FAILED", swedish ? "ok" : "FAILED");
  return upper && swedish ? 0 : 1;
}
