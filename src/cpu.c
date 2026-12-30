#include <lean/lean.h>
#include <sys/resource.h>
LEAN_EXPORT lean_obj_res batch_cpu_us(void) {
    struct rusage r;
    getrusage(RUSAGE_SELF, &r);
    uint64_t t = (uint64_t)(r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000ULL + r.ru_utime.tv_usec + r.ru_stime.tv_usec;
    return lean_io_result_mk_ok(lean_box_uint64(t));
}
