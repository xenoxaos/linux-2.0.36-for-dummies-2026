#ifndef __ARCH_I386_ATOMIC__
#define __ARCH_I386_ATOMIC__

/*
 * Atomic operations that C can't guarantee us. Useful for
 * resource counting etc..
 */

#ifdef __SMP__
#define LOCK "lock ; "
#else
#define LOCK ""
#endif

typedef int atomic_t;

static __inline__ void atomic_add(atomic_t i, atomic_t *v)
{
	__asm__ __volatile__(
		LOCK "addl %1,%0"
		: "+m" (*v)
		: "ir" (i)
		: "cc", "memory");
}

static __inline__ void atomic_sub(atomic_t i, atomic_t *v)
{
	__asm__ __volatile__(
		LOCK "subl %1,%0"
		: "+m" (*v)
		: "ir" (i)
		: "cc", "memory");
}

static __inline__ void atomic_inc(atomic_t *v)
{
	__asm__ __volatile__(
		LOCK "incl %0"
		: "+m" (*v)
		:
		: "cc", "memory");
}

static __inline__ void atomic_dec(atomic_t *v)
{
	__asm__ __volatile__(
		LOCK "decl %0"
		: "+m" (*v)
		:
		: "cc", "memory");
}

static __inline__ int atomic_dec_and_test(atomic_t *v)
{
	unsigned char c;

	__asm__ __volatile__(
		LOCK "decl %0; sete %1"
		: "+m" (*v), "=qm" (c)
		:
		: "cc", "memory");

	return c != 0;
}

#endif
