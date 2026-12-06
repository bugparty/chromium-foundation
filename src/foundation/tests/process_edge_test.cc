// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

// Edge cases for foundation::RunProcess: launch failures, descriptor
// exhaustion and inheritance, large simultaneous stdout/stderr, timeout races
// and a documented limit (a descendant in a new session escapes containment).

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "base/at_exit.h"
#include "base/base_paths.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/files/file_path.h"
#include "base/path_service.h"
#include "base/strings/string_number_conversions.h"
#include "base/threading/platform_thread.h"
#include "base/time/time.h"
#include "foundation/allocator/foundation_allocator.h"
#include "foundation/process/run_process_linux.h"

namespace {

base::FilePath Exe() {
  base::FilePath p;
  CHECK(base::PathService::Get(base::FILE_EXE, &p));
  return p;
}

base::CommandLine Child(const char* mode, const char* arg = nullptr) {
  base::CommandLine c(Exe());
  c.AppendArg(mode);
  if (arg) c.AppendArg(arg);
  return c;
}

int ChildMain(const std::string& mode, const std::string& arg) {
  if (mode == "big") {
    // 3 MiB on each stream, interleaved, so both pipes fill at the same time.
    std::string chunk(65536, 'a');
    for (int i = 0; i < 48; ++i) {
      CHECK_EQ(write(STDOUT_FILENO, chunk.data(), chunk.size()),
               static_cast<ssize_t>(chunk.size()));
      CHECK_EQ(write(STDERR_FILENO, chunk.data(), chunk.size()),
               static_cast<ssize_t>(chunk.size()));
    }
    return 0;
  }
  if (mode == "sleep-ms") {
    int ms = 0;
    CHECK(base::StringToInt(arg, &ms));
    base::PlatformThread::Sleep(base::Milliseconds(ms));
    return 0;
  }
  if (mode == "fds") {
    DIR* d = opendir("/proc/self/fd");
    CHECK(d);
    int dir_fd = dirfd(d);
    std::string out;
    while (auto* e = readdir(d)) {
      if (e->d_name[0] == '.') continue;
      int fd = std::atoi(e->d_name);
      if (fd != dir_fd) out += std::to_string(fd) + ",";
    }
    closedir(d);
    std::fputs(out.c_str(), stdout);
    return 0;
  }
  if (mode == "setsid-leak") {
    int ready[2];
    CHECK_EQ(pipe(ready), 0);
    pid_t child = fork();
    CHECK_GE(child, 0);
    if (child == 0) {
      CHECK_GE(setsid(), 0);  // leaves the process group RunProcess signals
      close(ready[0]);
      // Close inherited stdout/stderr so the leak does not hold the pipes.
      close(STDOUT_FILENO);
      close(STDERR_FILENO);
      if (write(ready[1], "r", 1) != 1) _exit(1);
      close(ready[1]);
      for (int i = 0; i < 100; ++i) sleep(1);
      _exit(0);
    }
    close(ready[1]);
    char b;
    CHECK_EQ(read(ready[0], &b, 1), 1);
    std::printf("%d\n", child);
    std::fflush(stdout);
    for (;;) pause();
  }
  return 99;
}

int failures = 0;
#define EXPECT(cond)                                              \
  do {                                                            \
    if (!(cond)) {                                                \
      std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #cond); \
      ++failures;                                                 \
    }                                                             \
  } while (0)

}  // namespace

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto& args = base::CommandLine::ForCurrentProcess()->GetArgs();
  if (!args.empty()) return ChildMain(args[0], args.size() > 1 ? args[1] : "");

  // 1. Missing executable.
  {
    base::CommandLine c(base::FilePath("/nonexistent/foundation-no-such-binary"));
    auto r = foundation::RunProcess(c, {});
    std::printf("missing-exe: launched=%d exit=%d sig=%d err=%d\n", r.launched,
                r.exit_code.value_or(-1), r.termination_signal.value_or(-1),
                r.system_error);
    // base::LaunchProcess forks before exec, so the failure shows up as a
    // child exit status, not as a launch error.
    EXPECT(!r.timed_out);
    EXPECT(r.launched ? (r.exit_code.value_or(0) != 0 || r.termination_signal)
                      : r.system_error != 0);
  }
  // 2. Missing working directory.
  {
    foundation::ProcessOptions o;
    o.working_directory = base::FilePath("/nonexistent/foundation-no-such-dir");
    auto r = foundation::RunProcess(Child("sleep-ms", "0"), o);
    std::printf("missing-cwd: launched=%d exit=%d sig=%d err=%d\n", r.launched,
                r.exit_code.value_or(-1), r.termination_signal.value_or(-1),
                r.system_error);
    EXPECT(!r.timed_out);
    EXPECT(r.launched ? (r.exit_code.value_or(0) != 0 || r.termination_signal)
                      : r.system_error != 0);
  }
  // 3. Descriptor exhaustion: pipe creation must fail cleanly, no child left.
  {
    struct rlimit old;
    CHECK_EQ(getrlimit(RLIMIT_NOFILE, &old), 0);
    int open_fds = 0;
    for (int fd = 0; fd < 1024; ++fd)
      if (fcntl(fd, F_GETFD) != -1) ++open_fds;
    struct rlimit tight = {static_cast<rlim_t>(open_fds + 1), old.rlim_max};
    CHECK_EQ(setrlimit(RLIMIT_NOFILE, &tight), 0);
    auto r = foundation::RunProcess(Child("sleep-ms", "0"), {});
    CHECK_EQ(setrlimit(RLIMIT_NOFILE, &old), 0);
    std::printf("fd-exhaustion: launched=%d err=%d\n", r.launched, r.system_error);
    EXPECT(!r.launched);
    EXPECT(r.system_error == EMFILE);
    errno = 0;
    EXPECT(waitpid(-1, nullptr, WNOHANG) == -1 && errno == ECHILD);
  }
  // 4. Descriptor inheritance: only 0, 1, 2 reach the child.
  {
    int leaked = open("/dev/null", 0);  // O_RDONLY without CLOEXEC on purpose
    CHECK_GE(leaked, 3);
    auto r = foundation::RunProcess(Child("fds"), {});
    close(leaked);
    std::printf("child fds: %s\n", r.stdout_data.c_str());
    EXPECT(r.exit_code && *r.exit_code == 0);
    EXPECT(r.stdout_data == "0,1,2,");
  }
  // 5. Large simultaneous output, below the cap: complete and exact.
  {
    foundation::ProcessOptions o;
    o.max_output_bytes_per_stream = 8 * 1024 * 1024;
    o.timeout = base::Seconds(20);
    auto start = base::TimeTicks::Now();
    auto r = foundation::RunProcess(Child("big"), o);
    std::printf("big-output: %zu/%zu bytes in %lld ms\n", r.stdout_data.size(),
                r.stderr_data.size(),
                static_cast<long long>((base::TimeTicks::Now() - start).InMilliseconds()));
    EXPECT(r.exit_code && *r.exit_code == 0);
    EXPECT(!r.timed_out && !r.output_incomplete);
    EXPECT(!r.stdout_truncated && !r.stderr_truncated);
    EXPECT(r.stdout_data.size() == 3u * 1024 * 1024);
    EXPECT(r.stderr_data.size() == 3u * 1024 * 1024);
    EXPECT(r.system_error == 0);
  }
  // 6. Zero timeout: the child is killed promptly.
  {
    foundation::ProcessOptions o;
    o.timeout = base::Milliseconds(0);
    o.termination_grace = base::Milliseconds(100);
    auto start = base::TimeTicks::Now();
    auto r = foundation::RunProcess(Child("sleep-ms", "5000"), o);
    EXPECT(r.timed_out);
    EXPECT(r.termination_signal.has_value());
    EXPECT(base::TimeTicks::Now() - start < base::Seconds(3));
    EXPECT(r.system_error == 0);
  }
  // 7. Timeout race: child exit time straddles the deadline. Whatever the
  // interleaving, the result must be self-consistent and nothing may linger.
  {
    int timed_out = 0, finished = 0;
    for (int i = 0; i < 40; ++i) {
      foundation::ProcessOptions o;
      o.timeout = base::Milliseconds(100);
      o.termination_grace = base::Milliseconds(50);
      std::string ms = std::to_string(80 + i);  // 80..119 ms around the deadline
      auto r = foundation::RunProcess(Child("sleep-ms", ms.c_str()), o);
      EXPECT(r.launched && r.system_error == 0);
      EXPECT(r.exit_code.has_value() != r.termination_signal.has_value());
      if (r.timed_out) {
        ++timed_out;
        EXPECT(r.termination_signal.has_value() || r.exit_code.has_value());
      } else {
        ++finished;
        EXPECT(r.exit_code && *r.exit_code == 0);
      }
    }
    std::printf("timeout-race: finished=%d timed_out=%d of 40\n", finished, timed_out);
    errno = 0;
    EXPECT(waitpid(-1, nullptr, WNOHANG) == -1 && errno == ECHILD);
  }
  // 8. Documented limit: a descendant that calls setsid() escapes the group
  // kill. RunProcess does not contain it; callers needing that need cgroups or
  // a PID namespace, which Foundation does not provide.
  {
    foundation::ProcessOptions o;
    o.timeout = base::Milliseconds(500);
    o.termination_grace = base::Milliseconds(100);
    auto r = foundation::RunProcess(Child("setsid-leak"), o);
    int leaked = 0;
    CHECK(base::StringToInt(r.stdout_data.substr(0, r.stdout_data.find('\n')), &leaked));
    EXPECT(r.timed_out);
    bool alive = kill(leaked, 0) == 0;
    std::printf("setsid-leak: descendant %d alive after timeout kill: %s\n", leaked,
                alive ? "yes (not contained, documented limit)" : "no");
    EXPECT(alive);  // flips if containment ever improves; then update the docs
    if (alive) kill(leaked, SIGKILL);
  }
  std::printf("process edge cases: %s\n", failures ? "FAILED" : "passed");
  return failures ? 1 : 0;
}
