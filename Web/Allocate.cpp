// WASI reactors have no stderr. libc++'s default throwing new would pull in file
// descriptor imports just to print an allocation failure, even with exceptions off.
// Keep the normal allocator and trap on exhaustion. The game must drop that instance.
#include <cstdlib>
#include <new>

void* operator new(std::size_t n)
{
    if (void* p = std::malloc(n ? n : 1))
        return p;
    __builtin_trap();
}
void* operator new[](std::size_t n) { return ::operator new(n); }
