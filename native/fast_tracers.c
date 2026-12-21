/* SPDX-License-Identifier: Apache-2.0
 * Optional native tracer kernel (Gate 6 Q4 acceleration).
 *
 * Implements the same PCG64 XSL-RR 128/64 draws and deterministic Acklam
 * inverse-CDF Gaussian as core/math/rng.py and core/agents/tracers.py.
 * Built as a shared library and loaded through plugins/native_tracers.py;
 * core never imports this file or ctypes. The pure-Python core remains the
 * reference implementation; tests compare positions and RNG state bit-for-bit.
 */
#include <stdint.h>
#include <math.h>
#include <stddef.h>

typedef unsigned __int128 u128;

static const u128 PCG_MULT = (((u128)0x2360ED051FC65DA4ULL) << 64) | (u128)0x4385DF649FCCF645ULL;
static const double TWO_POW_53 = 9007199254740992.0;
static const double LN2 = 0.6931471805599453;

typedef struct {
    u128 state;
    u128 inc;
} pcg64_t;

static inline uint64_t rotr64(uint64_t value, unsigned rot) {
    rot &= 63u;
    if (rot == 0u) return value;
    return (value >> rot) | (value << (64u - rot));
}

static inline uint64_t pcg_next(pcg64_t *rng) {
    rng->state = rng->state * PCG_MULT + rng->inc;
    uint64_t x = (uint64_t)(rng->state >> 64) ^ (uint64_t)rng->state;
    unsigned rot = (unsigned)(rng->state >> 122);
    return rotr64(x, rot);
}

static inline double pcg_f64(pcg64_t *rng) {
    return (double)(pcg_next(rng) >> 11) * (1.0 / TWO_POW_53);
}

/* Software natural log matching core/math/rng.py _ln_deterministic. */
static double ln_deterministic(double x) {
    int e = 0;
    double m = frexp(x, &e);
    double z = (m - 1.0) / (m + 1.0);
    double z2 = z * z;
    double term = z;
    double total = 0.0;
    int k = 1;
    while (k < 200) {
        double add = term / (double)k;
        total += add;
        if (fabs(add) < 1e-20) break;
        term *= z2;
        k += 2;
    }
    return 2.0 * total + (double)e * LN2;
}

/* Acklam inverse normal CDF matching core/math/rng.py. */
static double inverse_normal_cdf(double p) {
    static const double a[6] = {
        -3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
        1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00
    };
    static const double b[5] = {
        -5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
        6.680131188771972e01, -1.328068155288572e01
    };
    static const double c[6] = {
        -7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
        -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00
    };
    static const double d[4] = {
        7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
        3.754408661907416e00
    };
    const double plow = 0.02425;
    const double phigh = 1.0 - plow;
    if (p < plow) {
        double q = sqrt(-2.0 * ln_deterministic(p));
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0);
    }
    if (p <= phigh) {
        double q = p - 0.5;
        double r = q * q;
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q /
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0);
    }
    double q = sqrt(-2.0 * ln_deterministic(1.0 - p));
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0);
}

static inline double pcg_gauss(pcg64_t *rng) {
    double u = ((double)(pcg_next(rng) >> 11) + 0.5) * (1.0 / TWO_POW_53);
    return inverse_normal_cdf(u);
}

/* state_io layout: [state_lo, state_hi, inc_lo, inc_hi] as uint64. */
void tracer_step(double *xs, double *ys, double *zs, int n,
                 const double *ux, const double *uy, const double *uz,
                 int nx, int ny, int nz,
                 double dx, double dt, double diffusion,
                 double lx, double ly, double lz,
                 uint64_t *state_io) {
    pcg64_t rng;
    rng.state = ((u128)state_io[1] << 64) | (u128)state_io[0];
    rng.inc = ((u128)state_io[3] << 64) | (u128)state_io[2];
    const double sigma = sqrt(2.0 * diffusion * dt);
    const double scale = dx / dt;
    const int nxy = nx * ny;
    for (int i = 0; i < n; ++i) {
        double x = xs[i], y = ys[i], z = zs[i];
        int ix = ((int)floor(x / dx)) % nx; if (ix < 0) ix += nx;
        int iy = ((int)floor(y / dx)) % ny; if (iy < 0) iy += ny;
        int iz = ((int)floor(z / dx)) % nz; if (iz < 0) iz += nz;
        int idx = ix + nx * iy + nxy * iz;
        double vx = ux[idx] * scale;
        double vy = uy[idx] * scale;
        double vz = uz[idx] * scale;
        x = fmod(x + vx * dt + sigma * pcg_gauss(&rng), lx); if (x < 0.0) x += lx;
        y = fmod(y + vy * dt + sigma * pcg_gauss(&rng), ly); if (y < 0.0) y += ly;
        z = fmod(z + vz * dt + sigma * pcg_gauss(&rng), lz); if (z < 0.0) z += lz;
        xs[i] = x; ys[i] = y; zs[i] = z;
    }
    state_io[0] = (uint64_t)rng.state;
    state_io[1] = (uint64_t)(rng.state >> 64);
    state_io[2] = (uint64_t)rng.inc;
    state_io[3] = (uint64_t)(rng.inc >> 64);
}
