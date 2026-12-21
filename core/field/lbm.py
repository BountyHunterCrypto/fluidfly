# SPDX-License-Identifier: Apache-2.0
"""D3Q19 lattice Boltzmann field with BGK collision and periodic streaming.

Model (lattice units, ``dx_lu = dt_lu = 1``)::

    f_i(x + c_i, t + 1) = f_i(x, t) - (f_i - f_i^eq) / tau + F_i
    rho = sum_i f_i
    rho*u = sum_i f_i*c_i + 0.5*F
    f_i^eq = w_i*rho*[1 + 3*(c_i.u) + 4.5*(c_i.u)^2 - 1.5*(u.u)]
    nu_lat = cs^2*(tau - 0.5),  cs^2 = 1/3

Optional Guo forcing is accepted as ``force=(fx, fy, fz)`` in lattice units
(per lattice time). With ``force=None`` the solver is pure BGK.

Physical conversions (SI)::

    u_phys      = u_lat * dx_m / dt_s
    nu_phys     = nu_lat * dx_m^2 / dt_s
    grad_phys   = grad_lat / dt_s
    Q_phys      = Q_lat / dt_s^2
    CFL         = max |u_lat|

The field also computes vorticity, the Q-criterion
``Q = 0.5*(||Omega||^2 - ||S||^2)``, and a 3D Jacobi pressure potential solving
``laplacian(p) = -rho * div((u.grad)u)`` on the periodic grid.

Must never: import display/adapters, use wall-clock time, or silently clamp an
invariant violation (callers run :mod:`core.field.invariants` checks).
"""
from __future__ import annotations

import math
import struct
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .invariants import check_tau

__all__ = [
    "CS2",
    "LATTICE_VELOCITIES",
    "LATTICE_WEIGHTS",
    "OPPOSITE",
    "LBMField",
    "kinematic_viscosity_lattice",
    "kinematic_viscosity_m2_s",
]

CS2 = 1.0 / 3.0

# D3Q19 velocity set (Qian, d'Humieres & Lallemand 1992 ordering).
CX = (0, 1, -1, 0, 0, 0, 0, 1, -1, 1, -1, 1, -1, 1, -1, 0, 0, 0, 0)
CY = (0, 0, 0, 1, -1, 0, 0, 1, -1, -1, 1, 0, 0, 0, 0, 1, -1, 1, -1)
CZ = (0, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, 1, -1, -1, 1, 1, -1, -1, 1)
LATTICE_VELOCITIES: Tuple[Tuple[int, int, int], ...] = tuple(zip(CX, CY, CZ))
LATTICE_WEIGHTS: Tuple[float, ...] = (1.0 / 3.0,) + (1.0 / 18.0,) * 6 + (1.0 / 36.0,) * 12
OPPOSITE: Tuple[int, ...] = (0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17)


def kinematic_viscosity_lattice(tau: float) -> float:
    """BGK kinematic viscosity in lattice units: cs^2*(tau - 0.5)."""
    check_tau(tau)
    return CS2 * (float(tau) - 0.5)


def kinematic_viscosity_m2_s(tau: float, dx_m: float, dt_s: float) -> float:
    """BGK kinematic viscosity in m^2/s: nu_lat * dx_m^2 / dt_s."""
    if dx_m <= 0.0 or dt_s <= 0.0:
        raise ValueError("dx_m and dt_s must be > 0")
    return kinematic_viscosity_lattice(tau) * dx_m * dx_m / dt_s


class LBMField:
    """Periodic D3Q19 BGK lattice with diagnostics for coupling and invariants."""

    def __init__(self, nx: int, ny: int, nz: int, dx_m: float, dt_s: float,
                 tau: float, rho0: float = 1.0):
        for name, v in (("nx", nx), ("ny", ny), ("nz", nz)):
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                raise ValueError(f"{name} must be an integer >= 1")
        for name, v in (("dx_m", dx_m), ("dt_s", dt_s)):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)) or v <= 0.0:
                raise ValueError(f"{name} must be finite and > 0")
        if not isinstance(rho0, (int, float)) or not math.isfinite(float(rho0)) or rho0 <= 0.0:
            raise ValueError("rho0 must be finite and > 0")
        self.tau = check_tau(tau)
        self.nx, self.ny, self.nz = nx, ny, nz
        self.dx_m, self.dt_s = float(dx_m), float(dt_s)
        self.n = nx * ny * nz
        self.rho0 = float(rho0)
        self._build_index_maps()

        self.f: List[List[float]] = [[LATTICE_WEIGHTS[i] * self.rho0 for _ in range(self.n)]
                                     for i in range(19)]
        self.rho: List[float] = [self.rho0] * self.n
        self.ux: List[float] = [0.0] * self.n
        self.uy: List[float] = [0.0] * self.n
        self.uz: List[float] = [0.0] * self.n
        self.pressure: List[float] = [0.0] * self.n
        self.q_criterion: List[float] = [0.0] * self.n
        self.vorticity_x: List[float] = [0.0] * self.n
        self.vorticity_y: List[float] = [0.0] * self.n
        self.vorticity_z: List[float] = [0.0] * self.n

        self.pressure_residual = 0.0
        self.pressure_max = 0.0
        self.max_speed_lattice = 0.0
        self.kinetic_energy = 0.0
        self.q_max_s2 = 0.0
        self.vorticity_max_s = 0.0
        self.mass = math.fsum(self.rho)
        self._compute_macroscopics()

    # ---- setup ------------------------------------------------------------
    def _build_index_maps(self) -> None:
        nx, ny, nz, n = self.nx, self.ny, self.nz, self.n
        xp = [0] * n
        xm = [0] * n
        yp = [0] * n
        ym = [0] * n
        zp = [0] * n
        zm = [0] * n
        for z in range(nz):
            zbase = z * ny * nx
            for y in range(ny):
                base = zbase + y * nx
                for x in range(nx):
                    idx = base + x
                    xp[idx] = base + (x + 1) % nx
                    xm[idx] = base + (x - 1) % nx
                    yp[idx] = x + nx * (((y + 1) % ny) + ny * z)
                    ym[idx] = x + nx * (((y - 1) % ny) + ny * z)
                    zp[idx] = x + nx * (y + ny * ((z + 1) % nz))
                    zm[idx] = x + nx * (y + ny * ((z - 1) % nz))
        self._xp, self._xm, self._yp, self._ym, self._zp, self._zm = xp, xm, yp, ym, zp, zm

        src: List[List[int]] = []
        for i in range(19):
            cx, cy, cz = CX[i], CY[i], CZ[i]
            arr = [0] * n
            for z in range(nz):
                sz = (z - cz) % nz
                for y in range(ny):
                    sy = (y - cy) % ny
                    base_dest = nx * (y + ny * z)
                    base_src = nx * (sy + ny * sz)
                    for x in range(nx):
                        arr[base_dest + x] = base_src + (x - cx) % nx
            src.append(arr)
        self._src = src

    def set_tau(self, tau: float) -> None:
        """Set a new BGK relaxation time; raises :class:`TauViolation` if <= 0.5."""
        self.tau = check_tau(tau)

    def viscosity_lattice(self) -> float:
        """Current kinematic viscosity in lattice units."""
        return kinematic_viscosity_lattice(self.tau)

    def viscosity_m2_s(self) -> float:
        """Current kinematic viscosity in m^2/s."""
        return kinematic_viscosity_m2_s(self.tau, self.dx_m, self.dt_s)

    def _expand(self, value, name: str) -> List[float]:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            v = float(value)
            if not math.isfinite(v):
                raise ValueError(f"{name} must be finite")
            return [v] * self.n
        if isinstance(value, (list, tuple)):
            if len(value) != self.n:
                raise ValueError(f"{name} length {len(value)} != grid size {self.n}")
            out = [float(v) for v in value]
            if not all(math.isfinite(v) for v in out):
                raise ValueError(f"{name} values must be finite")
            return out
        raise TypeError(f"{name} must be a scalar or sequence of length {self.n}")

    def initialize_rest(self, rho0: Optional[float] = None) -> None:
        """Reset the field to a uniform rest state."""
        self.initialize_equilibrium(self.rho0 if rho0 is None else rho0, 0.0, 0.0, 0.0)

    def initialize_equilibrium(self, rho0: float = 1.0, ux=0.0, uy=0.0, uz=0.0) -> None:
        """Reset ``f`` to local Maxwellian equilibrium for a velocity field.

        ``ux/uy/uz`` are lattice-unit velocities; each may be a scalar or a
        sequence of length ``n``. This is a setup/test helper and does not apply
        forcing or viscosity.
        """
        if not isinstance(rho0, (int, float)) or not math.isfinite(float(rho0)) or rho0 <= 0.0:
            raise ValueError("rho0 must be finite and > 0")
        r = float(rho0)
        uxl = self._expand(ux, "ux")
        uyl = self._expand(uy, "uy")
        uzl = self._expand(uz, "uz")
        f = self.f
        for idx in range(self.n):
            ux_i, uy_i, uz_i = uxl[idx], uyl[idx], uzl[idx]
            uu = ux_i * ux_i + uy_i * uy_i + uz_i * uz_i
            for i in range(19):
                cu = CX[i] * ux_i + CY[i] * uy_i + CZ[i] * uz_i
                f[i][idx] = LATTICE_WEIGHTS[i] * r * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * uu)
        self.pressure = [0.0] * self.n
        self.pressure_residual = 0.0
        self.pressure_max = 0.0
        self._compute_macroscopics()
        self._compute_q_and_vorticity()
        self._solve_pressure(0)

    # ---- solver -----------------------------------------------------------
    def step(self, force: Optional[Sequence[Sequence[float]]] = None,
             pressure_sweeps: int = 0) -> None:
        """Advance one BGK collision + periodic streaming step.

        ``force`` is an optional ``(fx, fy, fz)`` triple of sequences in lattice
        units. ``pressure_sweeps`` Jacobi sweeps are performed after streaming.
        """
        if not isinstance(pressure_sweeps, int) or isinstance(pressure_sweeps, bool) or pressure_sweeps < 0:
            raise ValueError("pressure_sweeps must be an integer >= 0")
        fx = fy = fz = None
        if force is not None:
            if not isinstance(force, (list, tuple)) or len(force) != 3:
                raise ValueError("force must be a (fx, fy, fz) triple")
            fx = self._expand(force[0], "force.x")
            fy = self._expand(force[1], "force.y")
            fz = self._expand(force[2], "force.z")

        n = self.n
        tau = self.tau
        inv_tau = 1.0 / tau
        f = self.f
        post = [[0.0] * n for _ in range(19)]
        cx, cy, cz = CX, CY, CZ
        weights = LATTICE_WEIGHTS
        has_force = fx is not None
        force_coeff = (1.0 - 0.5 * inv_tau) if has_force else 0.0

        for idx in range(n):
            rho = 0.0
            mx = 0.0
            my = 0.0
            mz = 0.0
            for i in range(19):
                fi = f[i][idx]
                rho += fi
                mx += fi * cx[i]
                my += fi * cy[i]
                mz += fi * cz[i]
            if rho == 0.0:
                raise ZeroDivisionError(f"zero density at cell {idx}")
            if has_force:
                fxi, fyi, fzi = fx[idx], fy[idx], fz[idx]
                ux = (mx + 0.5 * fxi) / rho
                uy = (my + 0.5 * fyi) / rho
                uz = (mz + 0.5 * fzi) / rho
            else:
                fxi = fyi = fzi = 0.0
                ux = mx / rho
                uy = my / rho
                uz = mz / rho
            uu = ux * ux + uy * uy + uz * uz
            for i in range(19):
                fi = f[i][idx]
                cxi, cyi, czi = cx[i], cy[i], cz[i]
                cu = cxi * ux + cyi * uy + czi * uz
                feq = weights[i] * rho * (1.0 + 3.0 * cu + 4.5 * cu * cu - 1.5 * uu)
                val = fi - (fi - feq) * inv_tau
                if has_force:
                    cf = cxi * fxi + cyi * fyi + czi * fzi
                    cmu = (cxi - ux) * fxi + (cyi - uy) * fyi + (czi - uz) * fzi
                    val += force_coeff * weights[i] * (3.0 * cmu + 9.0 * cu * cf)
                post[i][idx] = val

        src = self._src
        self.f = [[post[i][j] for j in src[i]] for i in range(19)]
        self._compute_macroscopics()
        self._compute_q_and_vorticity()
        self._solve_pressure(pressure_sweeps)

    def _compute_macroscopics(self) -> None:
        n = self.n
        f = self.f
        cx, cy, cz = CX, CY, CZ
        rho = [0.0] * n
        ux = [0.0] * n
        uy = [0.0] * n
        uz = [0.0] * n
        max_u2 = 0.0
        ke = 0.0
        for idx in range(n):
            r = 0.0
            mx = 0.0
            my = 0.0
            mz = 0.0
            for i in range(19):
                fi = f[i][idx]
                r += fi
                mx += fi * cx[i]
                my += fi * cy[i]
                mz += fi * cz[i]
            if r != 0.0:
                inv_r = 1.0 / r
                ux_i = mx * inv_r
                uy_i = my * inv_r
                uz_i = mz * inv_r
            else:
                ux_i = uy_i = uz_i = 0.0
            rho[idx] = r
            ux[idx] = ux_i
            uy[idx] = uy_i
            uz[idx] = uz_i
            u2 = ux_i * ux_i + uy_i * uy_i + uz_i * uz_i
            if u2 > max_u2:
                max_u2 = u2
            ke += 0.5 * r * u2
        self.rho = rho
        self.ux = ux
        self.uy = uy
        self.uz = uz
        self.max_speed_lattice = math.sqrt(max_u2)
        self.kinetic_energy = ke
        self.mass = math.fsum(rho)

    def _compute_q_and_vorticity(self) -> None:
        n = self.n
        ux, uy, uz = self.ux, self.uy, self.uz
        xp, xm, yp, ym, zp, zm = self._xp, self._xm, self._yp, self._ym, self._zp, self._zm
        inv_dt = 1.0 / self.dt_s
        q_arr = [0.0] * n
        wx_arr = [0.0] * n
        wy_arr = [0.0] * n
        wz_arr = [0.0] * n
        q_max = 0.0
        v_max = 0.0
        for idx in range(n):
            ixp, ixm = xp[idx], xm[idx]
            iyp, iym = yp[idx], ym[idx]
            izp, izm = zp[idx], zm[idx]
            dux_dx = (ux[ixp] - ux[ixm]) * 0.5 * inv_dt
            dux_dy = (ux[iyp] - ux[iym]) * 0.5 * inv_dt
            dux_dz = (ux[izp] - ux[izm]) * 0.5 * inv_dt
            duy_dx = (uy[ixp] - uy[ixm]) * 0.5 * inv_dt
            duy_dy = (uy[iyp] - uy[iym]) * 0.5 * inv_dt
            duy_dz = (uy[izp] - uy[izm]) * 0.5 * inv_dt
            duz_dx = (uz[ixp] - uz[ixm]) * 0.5 * inv_dt
            duz_dy = (uz[iyp] - uz[iym]) * 0.5 * inv_dt
            duz_dz = (uz[izp] - uz[izm]) * 0.5 * inv_dt
            sxx, syy, szz = dux_dx, duy_dy, duz_dz
            sxy = 0.5 * (dux_dy + duy_dx)
            sxz = 0.5 * (dux_dz + duz_dx)
            syz = 0.5 * (duy_dz + duz_dy)
            s2 = sxx * sxx + syy * syy + szz * szz + 2.0 * (sxy * sxy + sxz * sxz + syz * syz)
            ox = duz_dy - duy_dz
            oy = dux_dz - duz_dx
            oz = duy_dx - dux_dy
            w2 = ox * ox + oy * oy + oz * oz
            qv = 0.5 * (0.5 * w2 - s2)
            q_arr[idx] = qv
            wx_arr[idx] = ox
            wy_arr[idx] = oy
            wz_arr[idx] = oz
            if qv > q_max:
                q_max = qv
            if w2 > v_max:
                v_max = w2
        self.q_criterion = q_arr
        self.vorticity_x = wx_arr
        self.vorticity_y = wy_arr
        self.vorticity_z = wz_arr
        self.q_max_s2 = q_max
        self.vorticity_max_s = math.sqrt(v_max)

    def _solve_pressure(self, sweeps: int) -> None:
        """Jacobi sweeps for laplacian(p) = -rho*div((u.grad)u), periodic, dx=1."""
        n = self.n
        if sweeps <= 0:
            self.pressure_residual = 0.0
            self.pressure_max = max((abs(v) for v in self.pressure), default=0.0)
            return
        ux, uy, uz, rho = self.ux, self.uy, self.uz, self.rho
        xp, xm, yp, ym, zp, zm = self._xp, self._xm, self._yp, self._ym, self._zp, self._zm
        ax = [0.0] * n
        ay = [0.0] * n
        az = [0.0] * n
        for idx in range(n):
            ixp, ixm = xp[idx], xm[idx]
            iyp, iym = yp[idx], ym[idx]
            izp, izm = zp[idx], zm[idx]
            ux_i, uy_i, uz_i = ux[idx], uy[idx], uz[idx]
            dux_dx = (ux[ixp] - ux[ixm]) * 0.5
            dux_dy = (ux[iyp] - ux[iym]) * 0.5
            dux_dz = (ux[izp] - ux[izm]) * 0.5
            duy_dx = (uy[ixp] - uy[ixm]) * 0.5
            duy_dy = (uy[iyp] - uy[iym]) * 0.5
            duy_dz = (uy[izp] - uy[izm]) * 0.5
            duz_dx = (uz[ixp] - uz[ixm]) * 0.5
            duz_dy = (uz[iyp] - uz[iym]) * 0.5
            duz_dz = (uz[izp] - uz[izm]) * 0.5
            ax[idx] = ux_i * dux_dx + uy_i * dux_dy + uz_i * dux_dz
            ay[idx] = ux_i * duy_dx + uy_i * duy_dy + uz_i * duy_dz
            az[idx] = ux_i * duz_dx + uy_i * duz_dy + uz_i * duz_dz
        rhs = [0.0] * n
        for idx in range(n):
            div_a = ((ax[xp[idx]] - ax[xm[idx]]) * 0.5
                     + (ay[yp[idx]] - ay[ym[idx]]) * 0.5
                     + (az[zp[idx]] - az[zm[idx]]) * 0.5)
            rhs[idx] = -rho[idx] * div_a
        p = self.pressure
        residual = 0.0
        for _ in range(sweeps):
            p_new = [0.0] * n
            residual = 0.0
            for idx in range(n):
                s = (p[xp[idx]] + p[xm[idx]] + p[yp[idx]] + p[ym[idx]]
                     + p[zp[idx]] + p[zm[idx]] - rhs[idx]) / 6.0
                p_new[idx] = s
                diff = abs(s - p[idx])
                if diff > residual:
                    residual = diff
            p = p_new
        self.pressure = p
        self.pressure_residual = residual
        self.pressure_max = max((abs(v) for v in p), default=0.0)

    # ---- diagnostics ------------------------------------------------------
    def cores_above(self, threshold_s2: float) -> List[Dict[str, object]]:
        """Return local Q-criterion maxima above ``threshold_s2`` (physical s^-2).

        A cell is a candidate if Q > threshold and Q is >= all six periodic
        neighbours, with index tie-breaking so plateaus emit exactly one core.
        """
        if not isinstance(threshold_s2, (int, float)) or isinstance(threshold_s2, bool) \
                or not math.isfinite(float(threshold_s2)) or threshold_s2 < 0.0:
            raise ValueError("threshold_s2 must be a finite number >= 0")
        q = self.q_criterion
        xp, xm, yp, ym, zp, zm = self._xp, self._xm, self._yp, self._ym, self._zp, self._zm
        nx, ny = self.nx, self.ny
        cores: List[Dict[str, object]] = []
        for idx in range(self.n):
            qv = q[idx]
            if qv <= threshold_s2:
                continue
            is_max = True
            for nb in (xp[idx], xm[idx], yp[idx], ym[idx], zp[idx], zm[idx]):
                qn = q[nb]
                if qn > qv or (qn == qv and nb < idx):
                    is_max = False
                    break
            if not is_max:
                continue
            cores.append({
                "cell": idx,
                "x": idx % nx,
                "y": (idx // nx) % ny,
                "z": idx // (nx * ny),
                "q_s2": qv,
                "vorticity_s": [self.vorticity_x[idx], self.vorticity_y[idx], self.vorticity_z[idx]],
            })
        return cores

    def state_bytes(self) -> bytes:
        """Canonical little-endian float64 bytes of all 19 populations."""
        flat = [v for fi in self.f for v in fi]
        return struct.pack(f"<{len(flat)}d", *flat)

    def pressure_bytes(self) -> bytes:
        """Canonical little-endian float64 bytes of the pressure potential."""
        return struct.pack(f"<{len(self.pressure)}d", *self.pressure)

    def restore_state(self, f_bytes: bytes, pressure_bytes: Optional[bytes] = None) -> None:
        """Restore populations and pressure from canonical little-endian bytes."""
        expected = 19 * self.n * 8
        if len(f_bytes) != expected:
            raise ValueError(f"population bytes length {len(f_bytes)} != {expected}")
        flat = struct.unpack(f"<{19 * self.n}d", f_bytes)
        if not all(math.isfinite(v) for v in flat):
            raise ValueError("population state contains non-finite values")
        n = self.n
        self.f = [list(flat[i * n:(i + 1) * n]) for i in range(19)]
        if pressure_bytes is None:
            self.pressure = [0.0] * n
        else:
            if len(pressure_bytes) != n * 8:
                raise ValueError(f"pressure bytes length {len(pressure_bytes)} != {n * 8}")
            pressure = list(struct.unpack(f"<{n}d", pressure_bytes))
            if not all(math.isfinite(v) for v in pressure):
                raise ValueError("pressure state contains non-finite values")
            self.pressure = pressure
        self._compute_macroscopics()
        self._compute_q_and_vorticity()
        self.pressure_residual = 0.0
        self.pressure_max = max((abs(v) for v in self.pressure), default=0.0)

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return f"LBMField({self.nx}x{self.ny}x{self.nz}, tau={self.tau})"
