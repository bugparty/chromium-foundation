// Copyright 2026 Chromium Foundation contributors
// Use of this source code is governed by a BSD-style license.

#include <memory>
#include <vector>

#include "base/at_exit.h"
#include "foundation/allocator/foundation_allocator.h"
#include "base/cancelable_callback.h"
#include "base/check.h"
#include "base/functional/bind.h"
#include "base/location.h"
#include "base/memory/weak_ptr.h"
#include "base/run_loop.h"
#include "base/task/bind_post_task.h"
#include "base/task/sequenced_task_runner.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/single_thread_task_runner.h"
#include "base/task/task_traits.h"
#include "base/task/thread_pool.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "base/time/time.h"

class Receiver {
 public:
  explicit Receiver(bool* called) : called_(called) {}
  void Call() { *called_ = true; }
  base::WeakPtr<Receiver> GetWeakPtr() { return weak_factory_.GetWeakPtr(); }

 private:
  bool* called_;
  base::WeakPtrFactory<Receiver> weak_factory_{this};
};

int main() {
  foundation::InitializeAllocator();
  base::AtExitManager at_exit;
  base::SingleThreadTaskExecutor executor;
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("foundation-runtime");
  {
    bool blocking_task_ran = false;
    base::RunLoop loop;
    CHECK(base::ThreadPool::PostTaskAndReply(
        FROM_HERE, {base::MayBlock()},
        base::BindOnce([](bool* ran) { *ran = true; }, &blocking_task_ran),
        loop.QuitClosure()));
    loop.Run();
    CHECK(blocking_task_ran);
  }
  {
    std::vector<int> order;
    auto sequence = base::ThreadPool::CreateSequencedTaskRunner({});
    base::RunLoop loop;
    for (int i = 0; i < 8; ++i) {
      CHECK(sequence->PostTask(FROM_HERE,
                               base::BindOnce([](std::vector<int>* values, int n) {
                                 values->push_back(n);
                               }, &order, i)));
    }
    CHECK(sequence->PostTask(FROM_HERE,
                             base::BindPostTaskToCurrentDefault(loop.QuitClosure())));
    loop.Run();
    CHECK_EQ(order.size(), 8u);
    for (int i = 0; i < 8; ++i) CHECK_EQ(order[i], i);
  }
  {
    base::RunLoop loop;
    auto start = base::TimeTicks::Now();
    CHECK(base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
        FROM_HERE, loop.QuitClosure(), base::Milliseconds(30)));
    loop.Run();
    CHECK_GE(base::TimeTicks::Now() - start, base::Milliseconds(30));
  }
  {
    int count = 0;
    base::CancelableOnceClosure callback(
        base::BindOnce([](int* value) { ++*value; }, &count));
    auto canceled = callback.callback();
    callback.Cancel();
    std::move(canceled).Run();
    CHECK_EQ(count, 0);
    auto ordinary = base::BindOnce([](int* value) { ++*value; }, &count);
    std::move(ordinary).Run();
    CHECK_EQ(count, 1);
    bool called = false;
    auto receiver = std::make_unique<Receiver>(&called);
    auto weak_callback = base::BindOnce(&Receiver::Call, receiver->GetWeakPtr());
    receiver.reset();
    std::move(weak_callback).Run();
    CHECK(!called);
  }
  base::ThreadPoolInstance::Get()->Shutdown();
}
