// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.
#include "foundation/process/run_process_linux.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <climits>

#include "base/files/scoped_file.h"
#include "base/process/launch.h"
#include "base/process/process.h"
#include "base/time/time.h"

namespace foundation {
namespace {
bool Pipe(base::ScopedFD& reader, base::ScopedFD& writer) {
  int fd[2];
  if (pipe2(fd, O_CLOEXEC)) return false;
  reader.reset(fd[0]);
  writer.reset(fd[1]);
  int flags = fcntl(reader.get(), F_GETFL);
  return flags >= 0 && fcntl(reader.get(), F_SETFL, flags | O_NONBLOCK) == 0;
}
void Drain(base::ScopedFD& fd, std::string& output, size_t limit,
           bool& truncated, int& error) {
  char buffer[16384];
  for (int batch = 0; batch < 16 && fd.is_valid(); ++batch) {
    ssize_t n = read(fd.get(), buffer, sizeof(buffer));
    if (n > 0) {
      size_t take = std::min(static_cast<size_t>(n), limit - output.size());
      output.append(buffer, take);
      truncated |= take != static_cast<size_t>(n);
    } else if (n == 0) {
      fd.reset();
    } else if (errno == EINTR) {
      continue;
    } else if (errno == EAGAIN || errno == EWOULDBLOCK) {
      break;
    } else {
      if (!error) error = errno;
      fd.reset();
    }
  }
}
}  // namespace

ProcessResult RunProcess(const base::CommandLine& command,
                         const ProcessOptions& options) {
  ProcessResult result;
  if (options.timeout.is_negative() || options.termination_grace.is_negative()) {
    result.system_error = EINVAL;
    return result;
  }
  base::ScopedFD out, out_write, err, err_write;
  if (!Pipe(out, out_write) || !Pipe(err, err_write)) {
    result.system_error = errno;
    return result;
  }
  base::LaunchOptions launch;
  launch.current_directory = options.working_directory;
  launch.environment = options.environment;
  launch.new_process_group = true;
  launch.fds_to_remap.emplace_back(out_write.get(), STDOUT_FILENO);
  launch.fds_to_remap.emplace_back(err_write.get(), STDERR_FILENO);
  base::Process process = base::LaunchProcess(command, launch);
  if (!process.IsValid()) {
    result.system_error = errno ? errno : EIO;
    return result;
  }
  result.launched = true;
  out_write.reset();
  err_write.reset();
  const pid_t pid = process.Pid();
  const auto deadline = base::TimeTicks::Now() + options.timeout;
  base::TimeTicks kill_deadline;
  base::TimeTicks drain_deadline;
  bool exited = false;
  siginfo_t info = {};
  for (;;) {
    Drain(out, result.stdout_data, options.max_output_bytes_per_stream,
          result.stdout_truncated, result.system_error);
    Drain(err, result.stderr_data, options.max_output_bytes_per_stream,
          result.stderr_truncated, result.system_error);
    if (!exited) {
      if (waitid(P_PID, pid, &info, WEXITED | WNOHANG | WNOWAIT) != 0) {
        if (errno != EINTR && !result.system_error) result.system_error = errno;
        if (errno != EINTR) {
          // The child may have been reaped externally; never signal a reused PID.
          return result;
        }
      } else if (info.si_pid == pid) {
        exited = true;
      }
    }
    auto now = base::TimeTicks::Now();
    if (!result.timed_out && !exited && now >= deadline) {
      result.timed_out = true;
      if (kill(-pid, SIGTERM) && errno != ESRCH && !result.system_error)
        result.system_error = errno;
      kill_deadline = now + options.termination_grace;
    }
    // Keep the leader unreaped while signaling its group, preventing PID reuse.
    if (result.timed_out && !result.sent_sigkill && now >= kill_deadline) {
      if (kill(-pid, SIGKILL) && errno != ESRCH && !result.system_error)
        result.system_error = errno;
      result.sent_sigkill = true;
      drain_deadline = now + base::Seconds(1);
    }
    if (exited && !out.is_valid() && !err.is_valid() &&
        (!result.timed_out || result.sent_sigkill)) break;
    // A descendant may hold a pipe after the leader exits. Do not wait forever.
    if (exited && !result.timed_out && drain_deadline.is_null())
      drain_deadline = now + base::Seconds(1);
    if (!drain_deadline.is_null() && now >= drain_deadline && exited) {
      result.output_incomplete = out.is_valid() || err.is_valid();
      break;
    }
    struct pollfd fds[2] = {{out.is_valid() ? out.get() : -1, POLLIN, 0},
                            {err.is_valid() ? err.get() : -1, POLLIN, 0}};
    int rc = poll(fds, 2, 20);
    if (rc < 0 && errno != EINTR && !result.system_error) result.system_error = errno;
  }
  int status = 0;
  pid_t waited;
  do { waited = waitpid(pid, &status, 0); } while (waited < 0 && errno == EINTR);
  if (waited == pid) {
    if (WIFEXITED(status)) result.exit_code = WEXITSTATUS(status);
    if (WIFSIGNALED(status)) result.termination_signal = WTERMSIG(status);
  } else if (!result.system_error) {
    result.system_error = errno;
  }
  return result;
}
}  // namespace foundation
