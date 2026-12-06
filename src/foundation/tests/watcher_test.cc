// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include <unistd.h>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/check.h"
#include "base/files/file_descriptor_watcher_posix.h"
#include "base/files/file_path_watcher.h"
#include "base/files/file_util.h"
#include "base/files/scoped_temp_dir.h"
#include "base/functional/bind.h"
#include "base/location.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/single_thread_task_runner.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "base/time/time.h"

int main() {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::SingleThreadTaskExecutor executor(base::MessagePumpType::IO);
  base::FileDescriptorWatcher descriptor_watcher(executor.task_runner());
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("foundation-watchers");
  {
    base::ScopedFD read_fd, write_fd;
    CHECK(base::CreatePipe(&read_fd, &write_fd));
    base::RunLoop loop;
    auto controller = base::FileDescriptorWatcher::WatchReadable(
        read_fd.get(), base::BindRepeating([](int fd, base::RunLoop* loop) {
          char byte = 0;
          CHECK_EQ(read(fd, &byte, 1), 1);
          CHECK_EQ(byte, 'x');
          loop->Quit();
        }, read_fd.get(), &loop));
    CHECK(controller);
    CHECK_EQ(write(write_fd.get(), "x", 1), 1);
    loop.Run();
  }
  {
    base::ScopedTempDir dir;
    CHECK(dir.CreateUniqueTempDir());
    auto path = dir.GetPath().AppendASCII("watched");
    CHECK(base::WriteFile(path, "before"));
    base::RunLoop loop;
    base::FilePathWatcher watcher;
    CHECK(watcher.Watch(path, base::FilePathWatcher::Type::kNonRecursive,
                        base::BindRepeating([](base::RunLoop* loop,
                                               const base::FilePath&, bool error) {
                          CHECK(!error);
                          loop->Quit();
                        }, &loop)));
    CHECK(base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
        FROM_HERE, base::BindOnce([](base::FilePath path) {
          CHECK(base::WriteFile(path, "after"));
        }, path), base::Milliseconds(30)));
    loop.Run();
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
