// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include <errno.h>
#include <fcntl.h>
#include <sys/wait.h>
#include <sys/prctl.h>
#include <signal.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <string>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/base_paths.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/files/file_util.h"
#include "base/files/scoped_temp_dir.h"
#include "base/files/scoped_file.h"
#include "base/path_service.h"
#include "base/process/launch.h"
#include "base/process/process.h"
#include "base/strings/string_number_conversions.h"
#include "base/threading/platform_thread.h"
#include "base/time/time.h"
#include "foundation/process/run_process_linux.h"

namespace {
volatile sig_atomic_t group_child = -1;
void GroupStop(int) {
  int status;
  while (waitpid(group_child, &status, 0) == -1 && errno == EINTR) {}
  _exit(0);
}
}

int main(int argc, char** argv) {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const auto* command = base::CommandLine::ForCurrentProcess();
  const auto& args = command->GetArgs();
  if (!args.empty()) {
    if (args[0] == "adapter-env") {
      CHECK_EQ(args.size(), 3u);
      base::FilePath cwd;
      CHECK(base::GetCurrentDirectory(&cwd));
      CHECK_EQ(cwd.value(), args[1]);
      CHECK(std::getenv("FOUNDATION_PROCESS_TEST"));
      CHECK_EQ(std::string(std::getenv("FOUNDATION_PROCESS_TEST")), args[2]);
      std::fputs("ok", stdout);
      std::fputs("error-stream", stderr);
      return 7;
    }
    if (args[0] == "orphan-pipe" || args[0] == "group-ignore") {
      int ready[2];
      CHECK_EQ(pipe(ready), 0);
      pid_t child = fork();
      CHECK_GE(child, 0);
      if (child == 0) {
        close(ready[0]);
        if (args[0] == "group-ignore") signal(SIGTERM, SIG_IGN);
        if (write(ready[1], "r", 1) != 1) _exit(1);
        close(ready[1]);
        if (args[0] == "orphan-pipe") {
          base::PlatformThread::Sleep(base::Seconds(2));
          _exit(0);
        }
        for (;;) pause();
      }
      close(ready[1]);
      char b;
      CHECK_EQ(read(ready[0], &b, 1), 1);
      close(ready[0]);
      std::printf("%d\n", child);
      std::fflush(stdout);
      if (args[0] == "orphan-pipe") return 0;
      for (;;) pause();
    }
    if (args[0] == "flood") {
      std::string chunk(8192, 'x');
      for (int i = 0; i < 128; ++i) {
        CHECK_EQ(write(STDOUT_FILENO, chunk.data(), chunk.size()), static_cast<ssize_t>(chunk.size()));
        CHECK_EQ(write(STDERR_FILENO, chunk.data(), chunk.size()), static_cast<ssize_t>(chunk.size()));
      }
      return 42;
    }
    if (args[0] == "ignore-term") {
      signal(SIGTERM, SIG_IGN);
      std::fputs("ready", stdout);
      std::fflush(stdout);
      for (;;) pause();
    }
    if (args[0] == "group") {
      struct sigaction action = {};
      action.sa_handler = GroupStop;
      sigemptyset(&action.sa_mask);
      CHECK_EQ(sigaction(SIGTERM, &action, nullptr), 0);
      int ready[2];
      CHECK_EQ(pipe(ready), 0);
      pid_t child = fork();
      CHECK_GE(child, 0);
      if (child == 0) {
        close(ready[0]);
        signal(SIGTERM, SIG_DFL);
        if (write(ready[1], "r", 1) != 1) _exit(1);
        close(ready[1]);
        for (;;) pause();
      }
      close(ready[1]);
      char ready_byte;
      CHECK_EQ(read(ready[0], &ready_byte, 1), 1);
      close(ready[0]);
      group_child = child;
      std::printf("%d\n", child);
      std::fflush(stdout);
      for (;;) pause();
    }
    if (args[0] == "sleep") {
      base::PlatformThread::Sleep(base::Seconds(30));
      return 0;
    }
    CHECK_EQ(args.size(), 3u);
    CHECK_EQ(args[0], "child");
    CHECK(std::getenv("FOUNDATION_PROCESS_TEST"));
    CHECK_EQ(std::string(std::getenv("FOUNDATION_PROCESS_TEST")), "configured");
    base::FilePath cwd;
    CHECK(base::GetCurrentDirectory(&cwd));
    CHECK_EQ(cwd.value(), args[1]);
    int fd = -1;
    CHECK(base::StringToInt(args[2], &fd));
    errno = 0;
    CHECK_EQ(fcntl(fd, F_GETFD), -1);
    CHECK_EQ(errno, EBADF);
    std::fputs("stdout-value", stdout);
    std::fputs("stderr-value", stderr);
    return 23;
  }
  base::ScopedTempDir temp;
  CHECK(temp.CreateUniqueTempDir());
  base::ScopedFD stdout_read, stdout_write, stderr_read, stderr_write;
  CHECK(base::CreatePipe(&stdout_read, &stdout_write));
  CHECK(base::CreatePipe(&stderr_read, &stderr_write));
  base::ScopedFD sentinel(open("/dev/null", O_RDONLY));
  CHECK(sentinel.is_valid());
  base::ScopedFD sentinel_high(fcntl(sentinel.get(), F_DUPFD, 200));
  CHECK(sentinel_high.is_valid());

  base::FilePath executable;
  CHECK(base::PathService::Get(base::FILE_EXE, &executable));
  base::CommandLine child(executable);
  child.AppendArg("child");
  child.AppendArg(temp.GetPath().value());
  child.AppendArg(base::NumberToString(sentinel_high.get()));
  base::LaunchOptions options;
  options.current_directory = temp.GetPath();
  options.environment["FOUNDATION_PROCESS_TEST"] = "configured";
  options.fds_to_remap.emplace_back(stdout_write.get(), STDOUT_FILENO);
  options.fds_to_remap.emplace_back(stderr_write.get(), STDERR_FILENO);
  base::Process process = base::LaunchProcess(child, options);
  CHECK(process.IsValid());
  stdout_write.reset();
  stderr_write.reset();
  int exit_code = 0;
  CHECK(process.WaitForExitWithTimeout(base::Seconds(10), &exit_code));
  CHECK_EQ(exit_code, 23);
  char out[32] = {};
  char err[32] = {};
  CHECK_EQ(read(stdout_read.get(), out, sizeof(out)), 12);
  CHECK_EQ(read(stderr_read.get(), err, sizeof(err)), 12);
  CHECK_EQ(std::string(out), "stdout-value");
  CHECK_EQ(std::string(err), "stderr-value");
  errno = 0;
  CHECK_EQ(waitpid(process.Pid(), nullptr, WNOHANG), -1);
  CHECK_EQ(errno, ECHILD);

  base::CommandLine sleepy(executable);
  sleepy.AppendArg("sleep");
  base::Process sleeper = base::LaunchProcess(sleepy, base::LaunchOptions());
  CHECK(sleeper.IsValid());
  CHECK(!sleeper.WaitForExitWithTimeout(base::Milliseconds(100), nullptr));
  CHECK(sleeper.Terminate(1, true));
  errno = 0;
  CHECK_EQ(waitpid(sleeper.Pid(), nullptr, WNOHANG), -1);
  CHECK_EQ(errno, ECHILD);

  {
    base::CommandLine command(executable);
    command.AppendArg("adapter-env");
    command.AppendArg(temp.GetPath().value());
    command.AppendArg("configured");
    foundation::ProcessOptions opts;
    opts.working_directory = temp.GetPath();
    opts.environment["FOUNDATION_PROCESS_TEST"] = "configured";
    auto result = foundation::RunProcess(command, opts);
    CHECK(result.launched && result.exit_code && *result.exit_code == 7);
    CHECK_EQ(result.system_error, 0);
    CHECK_EQ(result.stdout_data, "ok");
    CHECK_EQ(result.stderr_data, "error-stream");
  }
  {
    base::CommandLine flood(executable);
    flood.AppendArg("flood");
    foundation::ProcessOptions opts;
    opts.max_output_bytes_per_stream = 100000;
    auto result = foundation::RunProcess(flood, opts);
    CHECK(result.launched);
    CHECK_EQ(result.system_error, 0);
    CHECK(!result.timed_out);
    CHECK(result.exit_code && *result.exit_code == 42);
    CHECK_EQ(result.stdout_data.size(), 100000u);
    CHECK_EQ(result.stderr_data.size(), 100000u);
    CHECK(result.stdout_truncated && result.stderr_truncated);
    CHECK(!result.output_incomplete);
  }
  {
    base::CommandLine ignore(executable);
    ignore.AppendArg("ignore-term");
    foundation::ProcessOptions opts;
    opts.timeout = base::Milliseconds(300);
    opts.termination_grace = base::Milliseconds(150);
    auto result = foundation::RunProcess(ignore, opts);
    CHECK(result.launched && result.timed_out && result.sent_sigkill);
    CHECK_EQ(result.system_error, 0);
    CHECK_EQ(result.stdout_data, "ready");
    CHECK(result.termination_signal && *result.termination_signal == SIGKILL);
  }

  // The test acts as a subreaper solely to avoid leaving fixture grandchildren.
  CHECK_EQ(prctl(PR_SET_CHILD_SUBREAPER, 1), 0);
  for (const char* mode : {"orphan-pipe", "group-ignore"}) {
    base::CommandLine command(executable);
    command.AppendArg(mode);
    foundation::ProcessOptions opts;
    opts.timeout = base::Milliseconds(300);
    opts.termination_grace = base::Milliseconds(150);
    auto start = base::TimeTicks::Now();
    auto result = foundation::RunProcess(command, opts);
    CHECK(result.launched);
    CHECK_EQ(result.system_error, 0);
    CHECK_LT(base::TimeTicks::Now() - start, base::Seconds(4));
    int descendant = 0;
    CHECK(base::StringToInt(result.stdout_data.substr(0, result.stdout_data.find('\n')),
                            &descendant));
    if (std::string(mode) == "orphan-pipe") {
      CHECK(result.exit_code && *result.exit_code == 0);
      CHECK(result.output_incomplete);
      CHECK(!result.timed_out);
    } else {
      CHECK(result.timed_out && result.sent_sigkill);
      CHECK(result.termination_signal && *result.termination_signal == SIGTERM);
    }
    int descendant_status = 0;
    CHECK_EQ(waitpid(descendant, &descendant_status, 0), descendant);
    if (std::string(mode) == "group-ignore") {
      CHECK(WIFSIGNALED(descendant_status));
      CHECK_EQ(WTERMSIG(descendant_status), SIGKILL);
    } else {
      CHECK(WIFEXITED(descendant_status));
    }
  }
  CHECK_EQ(prctl(PR_SET_CHILD_SUBREAPER, 0), 0);

  base::ScopedFD group_read, group_write;
  CHECK(base::CreatePipe(&group_read, &group_write));
  base::CommandLine group(executable);
  group.AppendArg("group");
  base::LaunchOptions group_options;
  group_options.new_process_group = true;
  group_options.fds_to_remap.emplace_back(group_write.get(), STDOUT_FILENO);
  base::Process leader = base::LaunchProcess(group, group_options);
  CHECK(leader.IsValid());
  group_write.reset();
  char child_pid_buffer[32] = {};
  CHECK_GT(read(group_read.get(), child_pid_buffer, sizeof(child_pid_buffer) - 1), 0);
  int descendant = 0;
  CHECK(base::StringToInt(std::string(child_pid_buffer).substr(
                              0, std::string(child_pid_buffer).find('\n')),
                          &descendant));
  CHECK_GT(descendant, 0);
  CHECK_EQ(getpgid(descendant), leader.Pid());
  CHECK_EQ(kill(-leader.Pid(), SIGTERM), 0);
  CHECK(leader.WaitForExitWithTimeout(base::Seconds(10), &exit_code));
  CHECK_EQ(exit_code, 0);
  errno = 0;
  CHECK_EQ(kill(descendant, 0), -1);
  CHECK_EQ(errno, ESRCH);
}
