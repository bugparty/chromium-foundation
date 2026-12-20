// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.
#ifndef FOUNDATION_PROCESS_RUN_PROCESS_LINUX_H_
#define FOUNDATION_PROCESS_RUN_PROCESS_LINUX_H_

#include <optional>
#include <string>

#include "base/command_line.h"
#include "base/environment.h"
#include "base/files/file_path.h"
#include "base/time/time.h"

namespace foundation {

// Launch and capture settings for RunProcess.
struct ProcessOptions {
  // Empty means inherit the caller's working directory.
  base::FilePath working_directory;
  // Overrides applied on top of the inherited environment.
  base::EnvironmentMap environment;
  base::TimeDelta timeout = base::Seconds(30);
  // Time to wait after SIGTERM before sending SIGKILL.
  base::TimeDelta termination_grace = base::Seconds(1);
  size_t max_output_bytes_per_stream = 4 * 1024 * 1024;
};

// Outcome of RunProcess. Inspect every field; a POSIX spawn can still yield
// child exit 127 if exec fails.
struct ProcessResult {
  bool launched = false;
  bool timed_out = false;
  bool sent_sigkill = false;
  bool stdout_truncated = false;
  bool stderr_truncated = false;
  // True if output descriptors stayed open after the leader exited and the
  // post-exit drain hit its bound.
  bool output_incomplete = false;
  // Set only if the direct child exited normally. Signal deaths are separate.
  std::optional<int> exit_code;
  std::optional<int> termination_signal;
  int system_error = 0;
  std::string stdout_data;
  std::string stderr_data;
};

// Blocking; call on a MayBlock sequence. Kills the launched process group on
// timeout. Processes escaping that group are outside this API's control.
// This is not a sandbox or a process-tree containment API.
ProcessResult RunProcess(const base::CommandLine& command,
                         const ProcessOptions& options);
}  // namespace foundation
#endif
