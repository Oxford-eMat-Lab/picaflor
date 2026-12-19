"""numba-compiled kernels of :mod:`picaflor.pvk._compiled` (imported only when numba is available; module-level functions
so that numba's cache on disk works)."""
import math

import numba
import numpy as np

njit = numba.njit(cache=True, fastmath=False, nogil=True)


@njit
def bern(x):
    if abs(x) < 1e-6:
        return 1.0 - x / 2.0 + x * x / 12.0
    return x / math.expm1(x)


@njit
def dbern(x):
    if abs(x) < 1e-4:
        return -0.5 + x / 6.0
    em = math.expm1(x)
    return (em - x * (em + 1.0)) / (em * em)


@njit
def add(AB, r, c, val):
    AB[(AB.shape[0] - 1) // 3 * 2 + r - c, c] += val            # LAPACK layout, kl = ku = (rows - 1) / 3: 7, or 9 with two species


# ---- Fermi-Dirac statistics: picaflor.pvk.fermi in compiled form, the same pieces in the same order
@njit
def bed_both(x):
    """F_1/2 and its derivative by the approximation of Bednarczyk (``fermi._bednarczyk_both``)."""
    g = math.exp(-0.17 * (x + 1.0) ** 2)
    a = x ** 4 + 33.6 * x * (1.0 - 0.68 * g) + 50.0
    c = 0.75 * math.sqrt(math.pi)
    ex = math.exp(-x)
    den = c * a ** (-0.375) + ex
    da = 4 * x ** 3 + 33.6 * (1.0 - 0.68 * g) + 33.6 * x * 0.68 * g * 0.34 * (x + 1.0)
    return 1.0 / den, (0.375 * c * a ** (-1.375) * da + ex) / den ** 2


@njit
def chebval(x, c):
    """numpy.polynomial.chebyshev.chebval (Clenshaw), for a scalar."""
    nc = c.shape[0]
    if nc == 1:
        return c[0]
    if nc == 2:
        return c[0] + c[1] * x
    x2 = 2 * x
    c0 = c[nc - 2]
    c1 = c[nc - 1]
    for i in range(3, nc + 1):
        tmp = c0
        c0 = c[nc - i] - c1
        c1 = tmp + c1 * x2
    return c0 + c1 * x


@njit
def fd_both(x, fA, fB, fC, fD, fS):
    """F_1/2 and F_-1/2 (``fermi.fd_half``): series below fA[0], Chebyshev interpolants on (fA[i], fB[i]], Sommerfeld
    above fB[-1]."""
    if x <= fA[0]:
        mx = -x if -x > 4.0 else 4.0
        terms = int(math.ceil(37.0 / mx)) + 1
        if terms > 40:
            terms = 40
        s = 0.0
        ds = 0.0
        for k in range(terms, 0, -1):
            sg = 1.0 if (k + 1) % 2 == 0 else -1.0
            ek = math.exp(k * x)
            s = s + sg * ek * k ** -1.5
            ds = ds + sg * ek * k ** -0.5
        return s, ds
    ni = fA.shape[0]
    for i in range(ni):
        if fA[i] < x <= fB[i]:
            xx = (2 * x - (fA[i] + fB[i])) / (fB[i] - fA[i])
            return chebval(xx, fC[i]), chebval(xx, fD[i])
    g = math.gamma(2.5)
    s = 1.0
    ds = 0.0
    for k in range(1, fS.shape[0] + 1):
        ck = fS[k - 1]
        s = s + ck * x ** (-2 * k)
        ds = ds - 2 * k * ck * x ** (-2 * k - 1)
    return x ** 1.5 / g * s, (1.5 * x ** 0.5 * s + x ** 1.5 * ds) / g


@njit
def fd_density(fdk, x, fA, fB, fC, fD, fS):
    if fdk == 2:
        return bed_both(x)
    return fd_both(x, fA, fB, fC, fD, fS)


@njit
def fd_inv(fdk, y, fA, fB, fC, fD, fS):
    """eta with F(eta) = y (``Statistics.inv``): Newton on ln F from the Joyce-Dixon start, stop at a step below
    1e-14 max(1, |eta|)."""
    ly = math.log(y)
    if y < 8.0:
        e = ly + y / math.sqrt(8.0) - (3.0 / 16.0 - math.sqrt(3.0) / 9.0) * y * y
    else:
        e = (0.75 * math.sqrt(math.pi) * y) ** (2.0 / 3.0)
    for _ in range(30):
        f, df = fd_density(fdk, e, fA, fB, fC, fD, fS)
        step = (math.log(f) - ly) * f / df
        e -= step
        if not abs(step) > 1e-14 * max(1.0, abs(e)):
            break
    return e


@njit
def fd_mu(fdk, l, fA, fB, fC, fD, fS):
    """Excess chemical potential mu = eta - l of l = ln(n / N) and dmu/dl (``Statistics.mu``)."""
    e = fd_inv(fdk, math.exp(l), fA, fB, fC, fD, fS)
    f, df = fd_density(fdk, e, fA, fB, fC, fD, fS)
    return e - l, f / df - 1.0


@njit
def fd_mu_arr(fdk, l, fA, fB, fC, fD, fS):
    """fd_mu over an array of ln(n / N)."""
    mu = np.empty(l.shape[0])
    dmu = np.empty(l.shape[0])
    for i in range(l.shape[0]):
        mu[i], dmu[i] = fd_mu(fdk, l[i], fA, fB, fC, fD, fS)
    return mu, dmu


@njit
def surface_fd(present, ap, an, co, n, p, gam, dmun, dmup, ni):
    """``PVKStack._surface_fd``: an interface law (1/v_n = ap, 1/v_p = an) and a skin (co) with n p - ni^2 gamma."""
    x = n * p - ni * ni * gam
    R = 0.0
    Rn = 0.0
    Rp = 0.0
    if present:
        den = ap * (p + ni) + an * (n + ni)
        e = ni * ni * gam / den
        R, Rn, Rp = x / den, p / den - x * an / den ** 2 + e * dmun / n, n / den - x * ap / den ** 2 + e * dmup / p
    if co != 0.0:
        R += co * (n * p / gam - ni * ni)
        Rn += co * p / gam * (1.0 + dmun)
        Rp += co * n / gam * (1.0 + dmup)
    return R, Rn, Rp


@njit
def assemble(AB, res, psi, v, u, w, lE, lH, V, mode, level, la_old, hist, k0, dt,
             every, ip, iv, iu, iw, majE, majH, i0, i1, solved,
             c, w0, w1, w2, Nc3, Nv3, Ec3, Ev3, C3, vt, q,
             h, vol, G, Dn, Dp, Da, lim, B, tau_n, tau_p, srh, ni,
             recL, apL, anL, coL, recR, apR, anR, coR,
             lnNc, lnNv, Ecp, Evp, N0, lnfE, lnfH, cmE, cmH, cEc, cHc, wp,
             Fa, bcol, brow, scale, fdk, fA, fB, fC, fD, fS, sto, hsn, hsp, hsE, hsH, volE, volH):
    """Fill AB (zeroed, LAPACK layout, kl = ku = 7) and res; mode 0: a step in time, 1: frozen vacancies, 2: at rest
    (level). Returns gnum (mode 2) and leaves the vacancy fluxes in Fa, the bordering column and row in bcol, brow.
    With ``scale`` the rows are divided by their largest entry (res too, and bcol). ``fdk``: the statistics of
    electrons and holes, 0 Boltzmann, 1 Fermi-Dirac, 2 Bednarczyk (fA .. fS the interpolants of F_1/2).
    ``sto`` (mode 0): the carriers' storage, hsn .. hsH the history k1 S_old + k2 S_older of the stored
    numbers S of the perovskite's electrons and holes and of the layers' majority carriers, volE, volH the layers' node
    volumes."""
    nn = psi.shape[0]
    N = i1 - i0
    M = res.shape[0]
    nh = nn - i1 - 1
    a = np.empty(N + 1)
    n = np.empty(N + 1)
    p = np.empty(N + 1)
    for m in range(N + 1):
        a[m] = math.exp(v[m])
        n[m] = math.exp(u[m])
        p[m] = math.exp(w[m])
    nE = np.empty(i0 + 1)
    pH = np.empty(nh + 1)
    if solved:
        for m in range(i0):
            nE[m] = math.exp(lE[m])
        nE[i0] = math.exp(lnfE + u[0])
        pH[0] = math.exp(lnfH + w[N])
        for m in range(nh):
            pH[m + 1] = math.exp(lH[m])
    fd = fdk > 0
    mun = np.zeros(N + 1)
    dmun = np.zeros(N + 1)
    mup = np.zeros(N + 1)
    dmup = np.zeros(N + 1)
    gam = np.ones(N + 1)
    fEl = 1.0
    fHf = 1.0
    muE = np.zeros(i0 + 1)
    dmuE = np.zeros(i0 + 1)
    muH = np.zeros(nh + 1)
    dmuH = np.zeros(nh + 1)
    if fd:                                       # excess chemical potentials
        for m in range(N + 1):
            mun[m], dmun[m] = fd_mu(fdk, u[m] - lnNc, fA, fB, fC, fD, fS)
            mup[m], dmup[m] = fd_mu(fdk, w[m] - lnNv, fA, fB, fC, fD, fS)
            gam[m] = math.exp(-mun[m] - mup[m])
        if solved:
            etaE = u[0] - lnNc + mun[0] - (Ec3[0] - Ecp) / vt
            etaH = w[N] - lnNv + mup[N] + (Ev3[2] - Evp) / vt
            fE_, dfE_ = fd_density(fdk, etaE, fA, fB, fC, fD, fS)
            fH_, dfH_ = fd_density(fdk, etaH, fA, fB, fC, fD, fS)
            nE[i0] = Nc3[0] * fE_
            pH[0] = Nv3[2] * fH_
            fEl = Nc3[0] * dfE_ * (1.0 + dmun[0]) / nE[i0]
            fHf = Nv3[2] * dfH_ * (1.0 + dmup[N]) / pH[0]
            for m in range(i0 + 1):
                muE[m], dmuE[m] = fd_mu(fdk, math.log(nE[m] / Nc3[0]), fA, fB, fC, fD, fS)
            for m in range(nh + 1):
                muH[m], dmuH[m] = fd_mu(fdk, math.log(pH[m] / Nv3[2]), fA, fB, fC, fD, fS)
    # ---- Poisson
    for j in range(nn):
        F = 0.0
        D = 0.0
        for kk in range(2):
            k = 0 if kk == 0 else 2
            wk = w0[j] if k == 0 else w2[j]
            if not fd:
                nk = Nc3[k] * math.exp(min((psi[j] - Ec3[k]) / vt, 300.0))
                pk = Nv3[k] * math.exp(min((V - psi[j] + Ev3[k]) / vt, 300.0))
                dnk = nk
                dpk = pk
            elif (k == 0 and j <= i0) or (k == 2 and j >= i1):     # on the layer's own nodes
                fn_, dfn_ = fd_density(fdk, (psi[j] - Ec3[k]) / vt, fA, fB, fC, fD, fS)
                fp_, dfp_ = fd_density(fdk, (V - psi[j] + Ev3[k]) / vt, fA, fB, fC, fD, fS)
                nk = Nc3[k] * fn_
                pk = Nv3[k] * fp_
                dnk = Nc3[k] * dfn_
                dpk = Nv3[k] * dfp_
            else:
                nk = 0.0
                pk = 0.0
                dnk = 0.0
                dpk = 0.0
            if solved and k == 0:
                if j <= i0:
                    nk = nE[j]
                F += wk * (pk - nk + C3[k])
                D -= wk * dpk / vt
            elif solved and k == 2:
                if j >= i1:
                    pk = pH[j - i1]
                F += wk * (pk - nk + C3[k])
                D -= wk * dnk / vt
            else:
                F += wk * (pk - nk + C3[k])
                D -= wk * (dpk + dnk) / vt
        if i0 <= j <= i1:
            m = j - i0
            F += w1[m] * (p[m] - n[m] + a[m] - N0)
        F = q * F
        D = q * D
        if 0 < j < nn - 1:
            F += c[j] * (psi[j + 1] - psi[j]) - c[j - 1] * (psi[j] - psi[j - 1])
            D += -c[j] - c[j - 1]
        else:
            F = 0.0
            D = 1.0
        res[every[j]] = F
        add(AB, every[j], every[j], D)
    for j in range(1, nn - 1):
        add(AB, every[j], every[j + 1], c[j])
    for j in range(1, nn - 1):
        add(AB, every[j], every[j - 1], c[j - 1])
    for m in range(N + 1):
        if ip[m] > 0 and ip[m] < M - 1:
            add(AB, ip[m], iv[m], q * w1[m] * a[m])
    for m in range(N + 1):
        if ip[m] > 0 and ip[m] < M - 1:
            add(AB, ip[m], iu[m], -q * w1[m] * n[m])
    for m in range(N + 1):
        if ip[m] > 0 and ip[m] < M - 1:
            add(AB, ip[m], iw[m], q * w1[m] * p[m])
    if solved and not fd:
        for j in range(1, i0 + 1):
            add(AB, every[j], majE[j], -q * w0[j] * nE[j])
        for j in range(i1, nn - 1):
            add(AB, every[j], majH[j - i1], q * w2[j] * pH[j - i1])
    elif solved:                                 # the shared nodes' densities follow the perovskite's
        for j in range(1, i0 + 1):
            add(AB, every[j], majE[j], -q * w0[j] * nE[j] * (fEl if j == i0 else 1.0))
        for j in range(i1, nn - 1):
            add(AB, every[j], majH[j - i1], q * w2[j] * pH[j - i1] * (fHf if j == i1 else 1.0))
    # ---- carriers
    d = np.empty(N)
    bp = np.empty(N)                             # electrons: B(q_n), B(-q_n); holes: bpp = B(q_p), bmp = B(-q_p)
    bm = np.empty(N)
    bpp = np.empty(N)
    bmp = np.empty(N)
    Fn = np.empty(N)
    Fp = np.empty(N)
    gn = np.empty(N)
    gp = np.empty(N)
    for m in range(N):
        d[m] = (psi[i0 + m + 1] - psi[i0 + m]) / vt
        if fd:                                   # the effective potentials of the two carriers
            qn = d[m] - (mun[m + 1] - mun[m])
            qp = d[m] + (mup[m + 1] - mup[m])
        else:
            qn = d[m]
            qp = d[m]
        bp[m] = bern(qn)
        bm[m] = bern(-qn)
        dbp = dbern(qn)
        dbm = dbern(-qn)
        bpp[m] = bern(qp)
        bmp[m] = bern(-qp)
        dbpp = dbern(qp)
        dbmp = dbern(-qp)
        cn = Dn / h[m]
        cp = Dp / h[m]
        Fn[m] = -cn * (bp[m] * n[m + 1] - bm[m] * n[m])
        Fp[m] = -cp * (bmp[m] * p[m + 1] - bpp[m] * p[m])
        gn[m] = -cn * (dbp * n[m + 1] + dbm * n[m]) / vt
        gp[m] = cp * (dbmp * p[m + 1] + dbpp * p[m]) / vt
    R = np.empty(N + 1)
    Rn = np.empty(N + 1)
    Rp = np.empty(N + 1)
    rn = np.empty(N + 1)
    rp = np.empty(N + 1)
    for m in range(N + 1):
        dRdx = B
        if fd:                                   # n p - ni^2 gamma_n gamma_p
            x = n[m] * p[m] - ni * ni * gam[m]
        else:
            x = n[m] * p[m] - ni * ni
        Rm = B * x
        dn_ = B * p[m]
        dp_ = B * n[m]
        if srh:
            den = tau_n * (p[m] + ni) + tau_p * (n[m] + ni)
            Rm = Rm + x / den
            dn_ = dn_ + p[m] / den - x * tau_p / den ** 2
            dp_ = dp_ + n[m] / den - x * tau_n / den ** 2
            if fd:
                dRdx = dRdx + 1.0 / den
        if fd:
            e = dRdx * ni * ni * gam[m]
            dn_ = dn_ + e * dmun[m] / n[m]
            dp_ = dp_ + e * dmup[m] / p[m]
        R[m] = Rm
        Rn[m] = dn_
        Rp[m] = dp_
        rn[m] = vol[m] * (Rm - G[m])
        rp[m] = rn[m]
    for m in range(N):
        rn[m] += Fn[m]
        rn[m + 1] -= Fn[m]
        rp[m] += Fp[m]
        rp[m + 1] -= Fp[m]
    Rl = 0.0
    Rl_n = 0.0
    Rl_p = 0.0
    Rr = 0.0
    Rr_n = 0.0
    Rr_p = 0.0
    if not fd:
        if recL:
            x = n[0] * p[0] - ni * ni
            den = apL * (p[0] + ni) + anL * (n[0] + ni)
            Rl, Rl_n, Rl_p = x / den, p[0] / den - x * anL / den ** 2, n[0] / den - x * apL / den ** 2
        if coL != 0.0:
            Rl, Rl_n, Rl_p = Rl + coL * (n[0] * p[0] - ni * ni), Rl_n + coL * p[0], Rl_p + coL * n[0]
        if recR:
            x = n[N] * p[N] - ni * ni
            den = apR * (p[N] + ni) + anR * (n[N] + ni)
            Rr, Rr_n, Rr_p = x / den, p[N] / den - x * anR / den ** 2, n[N] / den - x * apR / den ** 2
        if coR != 0.0:
            Rr, Rr_n, Rr_p = Rr + coR * (n[N] * p[N] - ni * ni), Rr_n + coR * p[N], Rr_p + coR * n[N]
    else:                                        # n p - ni^2 gamma_n gamma_p (``PVKStack._surface_fd``)
        Rl, Rl_n, Rl_p = surface_fd(recL, apL, anL, coL, n[0], p[0], gam[0], dmun[0], dmup[0], ni)
        Rr, Rr_n, Rr_p = surface_fd(recR, apR, anR, coR, n[N], p[N], gam[N], dmun[N], dmup[N], ni)
    rp[0] += Rl
    rn[N] += Rr
    ps0 = psi[i0]
    psN = psi[i1]
    if not solved:
        rn[0] = u[0] - lnNc - (ps0 - Ecp) / vt
        rp[N] = w[N] - lnNv - (V - psN + Evp) / vt
        if fd:
            rn[0] += mun[0]
            rp[N] += mup[N]
    else:
        rn[0] += Rl
        rp[N] += Rr
    for m in range(N + 1):
        res[iu[m]] = rn[m]
        res[iw[m]] = rp[m]
    # electron rows
    for m in range(1, N):
        cn = Dn / h[m]
        add(AB, iu[m], iu[m + 1], -cn * bp[m] * n[m + 1])
        add(AB, iu[m], iu[m], cn * bm[m] * n[m])
        add(AB, iu[m], ip[m + 1], gn[m])
        add(AB, iu[m], ip[m], -gn[m])
    for m in range(N):
        cn = Dn / h[m]
        add(AB, iu[m + 1], iu[m + 1], cn * bp[m] * n[m + 1])
        add(AB, iu[m + 1], iu[m], -cn * bm[m] * n[m])
        add(AB, iu[m + 1], ip[m + 1], -gn[m])
        add(AB, iu[m + 1], ip[m], gn[m])
    for m in range(1, N + 1):
        add(AB, iu[m], iu[m], vol[m] * Rn[m] * n[m])
        add(AB, iu[m], iw[m], vol[m] * Rp[m] * p[m])
    add(AB, iu[N], iu[N], Rr_n * n[N])
    add(AB, iu[N], iw[N], Rr_p * p[N])
    if not solved:
        add(AB, iu[0], iu[0], 1.0)
        add(AB, iu[0], ip[0], -1.0 / vt)
    else:
        cn = Dn / h[0]
        add(AB, iu[0], iu[1], -cn * bp[0] * n[1])
        add(AB, iu[0], iu[0], cn * bm[0] * n[0])
        add(AB, iu[0], ip[1], gn[0])
        add(AB, iu[0], ip[0], -gn[0])
        add(AB, iu[0], iu[0], vol[0] * Rn[0] * n[0] + Rl_n * n[0])
        add(AB, iu[0], iw[0], vol[0] * Rp[0] * p[0] + Rl_p * p[0])
    if fd:                                       # the excess chemical potentials in the electron fluxes
        first = 0 if solved else 1
        for m in range(first, N):
            add(AB, iu[m], iu[m + 1], -gn[m] * vt * dmun[m + 1])
            add(AB, iu[m], iu[m], gn[m] * vt * dmun[m])
        for m in range(N):
            add(AB, iu[m + 1], iu[m + 1], -(-gn[m] * vt * dmun[m + 1]))
            add(AB, iu[m + 1], iu[m], -(gn[m] * vt * dmun[m]))
        if not solved:
            add(AB, iu[0], iu[0], dmun[0])
    # hole rows
    for m in range(N):
        cp = Dp / h[m]
        add(AB, iw[m], iw[m + 1], -cp * bmp[m] * p[m + 1])
        add(AB, iw[m], iw[m], cp * bpp[m] * p[m])
        add(AB, iw[m], ip[m + 1], gp[m])
        add(AB, iw[m], ip[m], -gp[m])
    for m in range(1, N):
        cp = Dp / h[m - 1]
        add(AB, iw[m], iw[m], cp * bmp[m - 1] * p[m])
        add(AB, iw[m], iw[m - 1], -cp * bpp[m - 1] * p[m - 1])
        add(AB, iw[m], ip[m], -gp[m - 1])
        add(AB, iw[m], ip[m - 1], gp[m - 1])
    for m in range(N):
        add(AB, iw[m], iw[m], vol[m] * Rp[m] * p[m])
        add(AB, iw[m], iu[m], vol[m] * Rn[m] * n[m])
    add(AB, iw[0], iw[0], Rl_p * p[0])
    add(AB, iw[0], iu[0], Rl_n * n[0])
    if not solved:
        add(AB, iw[N], iw[N], 1.0)
        add(AB, iw[N], ip[N], 1.0 / vt)
    else:
        cp = Dp / h[N - 1]
        add(AB, iw[N], iw[N], cp * bmp[N - 1] * p[N])
        add(AB, iw[N], iw[N - 1], -cp * bpp[N - 1] * p[N - 1])
        add(AB, iw[N], ip[N], -gp[N - 1])
        add(AB, iw[N], ip[N - 1], gp[N - 1])
        add(AB, iw[N], iw[N], vol[N] * Rp[N] * p[N] + Rr_p * p[N])
        add(AB, iw[N], iu[N], vol[N] * Rn[N] * n[N] + Rr_n * n[N])
        # electrons in the ETL
        FEl = 0.0
        for m in range(i0):
            dE = (psi[m + 1] - psi[m]) / vt
            if fd:
                dE = dE - (muE[m + 1] - muE[m])
            b1 = bern(dE)
            b0 = bern(-dE)
            FE = -cEc[m] * (b1 * nE[m + 1] - b0 * nE[m])
            y1 = -cEc[m] * b1 * nE[m + 1]
            y0 = cEc[m] * b0 * nE[m]
            gE = -cEc[m] * (dbern(dE) * nE[m + 1] + dbern(-dE) * nE[m]) / vt
            if fd:                               # d FE / d ln nE with mu; the shared node's density follows ln n
                y1 = (y1 - gE * vt * dmuE[m + 1]) * (fEl if m + 1 == i0 else 1.0)
                y0 = y0 + gE * vt * dmuE[m]
            if m >= 1:
                res[majE[m]] = FE - FEl
            FEl = FE
            if m >= 1:
                add(AB, majE[m], majE[m + 1], y1)
                add(AB, majE[m], majE[m], y0)
                add(AB, majE[m], every[m + 1], gE)
                add(AB, majE[m], every[m], -gE)
        res[majE[0]] = lE[0] - cmE
        res[iu[0]] -= FEl
        add(AB, majE[0], majE[0], 1.0)
        for m in range(i0):
            dE = (psi[m + 1] - psi[m]) / vt
            if fd:
                dE = dE - (muE[m + 1] - muE[m])
            b1 = bern(dE)
            b0 = bern(-dE)
            y1 = -cEc[m] * b1 * nE[m + 1]
            y0 = cEc[m] * b0 * nE[m]
            gE = -cEc[m] * (dbern(dE) * nE[m + 1] + dbern(-dE) * nE[m]) / vt
            if fd:
                y1 = (y1 - gE * vt * dmuE[m + 1]) * (fEl if m + 1 == i0 else 1.0)
                y0 = y0 + gE * vt * dmuE[m]
            add(AB, majE[m + 1], majE[m + 1], -y1)
            add(AB, majE[m + 1], majE[m], -y0)
            add(AB, majE[m + 1], every[m + 1], -gE)
            add(AB, majE[m + 1], every[m], gE)
        # holes in the HTL
        FH0 = 0.0
        FHl = 0.0
        for m in range(nh):
            dH = (psi[i1 + m + 1] - psi[i1 + m]) / vt
            if fd:
                dH = dH + (muH[m + 1] - muH[m])
            b1 = bern(-dH)
            b0 = bern(dH)
            FH = -cHc[m] * (b1 * pH[m + 1] - b0 * pH[m])
            if m == 0:
                FH0 = FH
            else:
                res[majH[m]] = FH - FHl
            FHl = FH
        res[majH[nh]] = lH[nh - 1] - cmH
        res[iw[N]] += FH0
        add(AB, majH[nh], majH[nh], 1.0)
        for m in range(nh):
            dH = (psi[i1 + m + 1] - psi[i1 + m]) / vt
            if fd:
                dH = dH + (muH[m + 1] - muH[m])
            b1 = bern(-dH)
            b0 = bern(dH)
            y1 = -cHc[m] * b1 * pH[m + 1]
            y0 = cHc[m] * b0 * pH[m]
            gH = cHc[m] * (dbern(-dH) * pH[m + 1] + dbern(dH) * pH[m]) / vt
            if fd:
                y1 = y1 + gH * vt * dmuH[m + 1]
                y0 = (y0 - gH * vt * dmuH[m]) * (fHf if m == 0 else 1.0)
            add(AB, majH[m], majH[m + 1], y1)
            add(AB, majH[m], majH[m], y0)
            add(AB, majH[m], every[i1 + m + 1], gH)
            add(AB, majH[m], every[i1 + m], -gH)
        for m in range(nh - 1):
            dH = (psi[i1 + m + 1] - psi[i1 + m]) / vt
            if fd:
                dH = dH + (muH[m + 1] - muH[m])
            b1 = bern(-dH)
            b0 = bern(dH)
            y1 = -cHc[m] * b1 * pH[m + 1]
            y0 = cHc[m] * b0 * pH[m]
            gH = cHc[m] * (dbern(-dH) * pH[m + 1] + dbern(dH) * pH[m]) / vt
            if fd:
                y1 = y1 + gH * vt * dmuH[m + 1]
                y0 = (y0 - gH * vt * dmuH[m]) * (fHf if m == 0 else 1.0)
            add(AB, majH[m + 1], majH[m + 1], -y1)
            add(AB, majH[m + 1], majH[m], -y0)
            add(AB, majH[m + 1], every[i1 + m + 1], -gH)
            add(AB, majH[m + 1], every[i1 + m], gH)
    if fd:                                       # the excess chemical potentials in the hole fluxes
        last = N if solved else N - 1
        for m in range(N):
            add(AB, iw[m], iw[m + 1], gp[m] * vt * dmup[m + 1])
            add(AB, iw[m], iw[m], -gp[m] * vt * dmup[m])
        for m in range(last):
            add(AB, iw[m + 1], iw[m + 1], -(gp[m] * vt * dmup[m + 1]))
            add(AB, iw[m + 1], iw[m], -(-gp[m] * vt * dmup[m]))
        if not solved:
            add(AB, iw[N], iw[N], dmup[N])
    # ---- vacancies
    gnum = 0.0
    for m in range(M):
        bcol[m] = 0.0
        brow[m] = 0.0
    if mode == 2:
        sa = 0.0
        for m in range(N + 1):
            ue = (psi[i0 + m] - level) / vt
            if lim == 0.0:
                res[iv[m]] = v[m] - math.log(N0) + ue
                dl = 1.0 / vt
            else:
                lae = ue if ue > 0.0 else 0.0
                res[iv[m]] = v[m] - math.log(lim) + (lae + math.log1p(math.exp(-abs(ue))))
                dl = (1.0 - a[m] / lim) / vt
            add(AB, iv[m], iv[m], 1.0)
            add(AB, iv[m], ip[m], dl)
            bcol[iv[m]] = -dl
            brow[iv[m]] = wp[m] * a[m] / N0
            sa += wp[m] * a[m]
        for m in range(N):
            Fa[m] = 0.0
        gnum = sa / N0 - 1.0
    elif mode == 1:
        for m in range(N + 1):
            res[iv[m]] = v[m] - la_old[m]
            add(AB, iv[m], iv[m], 1.0)
        for m in range(N):
            Fa[m] = 0.0
    else:
        for m in range(N + 1):
            res[iv[m]] = vol[m] * (k0 * a[m] + hist[m]) / dt
        for m in range(N):
            ca = Da / h[m]
            if lim == 0.0:
                qq = d[m]
                dmu0 = 0.0
                dmu1 = 0.0
            else:
                qq = d[m] + (-math.log1p(-a[m + 1] / lim)) - (-math.log1p(-a[m] / lim))
                dmu0 = a[m] / (lim - a[m])
                dmu1 = a[m + 1] / (lim - a[m + 1])
            bq = bern(qq)
            bmq = bern(-qq)
            Fa[m] = -ca * (bmq * a[m + 1] - bq * a[m])
            ga = ca * (dbern(-qq) * a[m + 1] + dbern(qq) * a[m])
            res[iv[m]] += Fa[m]
            res[iv[m + 1]] -= Fa[m]
        for m in range(N + 1):
            add(AB, iv[m], iv[m], vol[m] * a[m] * k0 / dt)
        for m in range(N):
            ca = Da / h[m]
            if lim == 0.0:
                qq = d[m]
                dmu0 = 0.0
                dmu1 = 0.0
            else:
                qq = d[m] + (-math.log1p(-a[m + 1] / lim)) - (-math.log1p(-a[m] / lim))
                dmu0 = a[m] / (lim - a[m])
                dmu1 = a[m + 1] / (lim - a[m + 1])
            bq = bern(qq)
            bmq = bern(-qq)
            ga = ca * (dbern(-qq) * a[m + 1] + dbern(qq) * a[m])
            d1 = -ca * bmq * a[m + 1] + ga * dmu1
            d0 = ca * bq * a[m] - ga * dmu0
            gav = ga / vt
            add(AB, iv[m], iv[m + 1], d1)
            add(AB, iv[m], iv[m], d0)
            add(AB, iv[m], ip[m + 1], gav)
            add(AB, iv[m], ip[m], -gav)
            add(AB, iv[m + 1], iv[m + 1], -d1)
            add(AB, iv[m + 1], iv[m], -d0)
            add(AB, iv[m + 1], ip[m + 1], -gav)
            add(AB, iv[m + 1], ip[m], gav)
    # ---- carrier storage: vol dn/dt on the balance rows (the shared nodes hold both half cells)
    if sto and mode == 0:
        for m in range(N + 1):
            if m > 0 or solved:
                S = vol[m] * n[m]
                dS = S
                if m == 0:
                    S += volE[i0] * nE[i0]
                    dS += volE[i0] * nE[i0] * fEl
                res[iu[m]] += (k0 * S + hsn[m]) / dt
                add(AB, iu[m], iu[m], k0 * dS / dt)
            if m < N or solved:
                S = vol[m] * p[m]
                dS = S
                if m == N:
                    S += volH[0] * pH[0]
                    dS += volH[0] * pH[0] * fHf
                res[iw[m]] += (k0 * S + hsp[m]) / dt
                add(AB, iw[m], iw[m], k0 * dS / dt)
        if solved:
            for m in range(1, i0):
                S = volE[m] * nE[m]
                res[majE[m]] += (k0 * S + hsE[m]) / dt
                add(AB, majE[m], majE[m], k0 * S / dt)
            for m in range(1, nh):
                S = volH[m] * pH[m]
                res[majH[m]] += (k0 * S + hsH[m]) / dt
                add(AB, majH[m], majH[m], k0 * S / dt)
    # ---- row scaling
    if scale:
        kb = (AB.shape[0] - 1) // 3
        for r in range(M):
            big = 0.0
            lo = r - kb if r - kb > 0 else 0
            hi = r + kb if r + kb < M - 1 else M - 1
            for cc in range(lo, hi + 1):
                e = abs(AB[2 * kb + r - cc, cc])
                if e > big:
                    big = e
            if big == 0.0:
                big = 1.0
            for cc in range(lo, hi + 1):
                AB[2 * kb + r - cc, cc] /= big
            res[r] = -res[r] / big
            bcol[r] = -bcol[r] / big
    return gnum


@njit
def species2(AB, res, psi, vc, mode, level2, lc_old, hist2, k0, dt, ip, ic, i0, N, w1, vt, q, h, vol, D2, lim2, N2, z2, wp,
             Fa, bcol2, brow2):
    """The second mobile ionic species, added to what :func:`assemble` (called without scaling) left in AB and res: its
    charge z2 (c - N2) in Poisson's rows, its own row (mode 0: a step in time, 1: frozen, 2: at rest with the level
    ``level2``), z2 times its flux added to Fa, the second bordering column and row in bcol2, brow2. Returns the number
    constraint of mode 2. ``lim2``: the ceiling, 0 for none. The equations of the numpy assembly, term by term."""
    nn = psi.shape[0]
    M = res.shape[0]
    c = np.empty(N + 1)
    for m in range(N + 1):
        c[m] = math.exp(vc[m])
    for m in range(N + 1):
        j = i0 + m
        if 0 < j < nn - 1:
            res[ip[m]] += q * w1[m] * z2 * (c[m] - N2)
            add(AB, ip[m], ic[m], q * w1[m] * z2 * c[m])
    for m in range(M):
        bcol2[m] = 0.0
        brow2[m] = 0.0
    gnum2 = 0.0
    if mode == 2:
        sc = 0.0
        for m in range(N + 1):
            ue = z2 * (psi[i0 + m] - level2) / vt
            if lim2 == 0.0:
                res[ic[m]] = vc[m] - math.log(N2) + ue
                dl = z2 / vt
            else:
                lae = ue if ue > 0.0 else 0.0
                res[ic[m]] = vc[m] - math.log(lim2) + (lae + math.log1p(math.exp(-abs(ue))))
                if ue > -700.0:
                    dl = z2 / (1.0 + math.exp(-ue)) / vt
                else:
                    dl = 0.0
            add(AB, ic[m], ic[m], 1.0)
            add(AB, ic[m], ip[m], dl)
            bcol2[ic[m]] = -dl
            brow2[ic[m]] = wp[m] * c[m] / N2
            sc += wp[m] * c[m]
        gnum2 = sc / N2 - 1.0
    elif mode == 1:
        for m in range(N + 1):
            res[ic[m]] = vc[m] - lc_old[m]
            add(AB, ic[m], ic[m], 1.0)
    else:
        for m in range(N + 1):
            res[ic[m]] = vol[m] * (k0 * c[m] + hist2[m]) / dt
            add(AB, ic[m], ic[m], vol[m] * c[m] * k0 / dt)
        for m in range(N):
            cc = D2 / h[m]
            qq = z2 * (psi[i0 + m + 1] - psi[i0 + m]) / vt
            dmu0 = 0.0
            dmu1 = 0.0
            if lim2 != 0.0:
                qq += (-math.log1p(-c[m + 1] / lim2)) - (-math.log1p(-c[m] / lim2))
                dmu0 = c[m] / (lim2 - c[m])
                dmu1 = c[m + 1] / (lim2 - c[m + 1])
            bq = bern(qq)
            bmq = bern(-qq)
            Fc = -cc * (bmq * c[m + 1] - bq * c[m])
            gc = cc * (dbern(-qq) * c[m + 1] + dbern(qq) * c[m])
            res[ic[m]] += Fc
            res[ic[m + 1]] -= Fc
            Fa[m] += z2 * Fc
            d1 = -cc * bmq * c[m + 1] + gc * dmu1
            d0 = cc * bq * c[m] - gc * dmu0
            gcv = z2 * gc / vt
            add(AB, ic[m], ic[m + 1], d1)
            add(AB, ic[m], ic[m], d0)
            add(AB, ic[m], ip[m + 1], gcv)
            add(AB, ic[m], ip[m], -gcv)
            add(AB, ic[m + 1], ic[m + 1], -d1)
            add(AB, ic[m + 1], ic[m], -d0)
            add(AB, ic[m + 1], ip[m + 1], -gcv)
            add(AB, ic[m + 1], ip[m], gcv)
    return gnum2


@njit
def scale_rows(AB, res, bcol, bcol2):
    """The row scaling of :func:`assemble`, done after :func:`species2`: every row divided by its largest entry, res
    and the two bordering columns with it and negated (the right-hand sides of the solve)."""
    M = res.shape[0]
    kb = (AB.shape[0] - 1) // 3
    for r in range(M):
        big = 0.0
        lo = r - kb if r - kb > 0 else 0
        hi = r + kb if r + kb < M - 1 else M - 1
        for cc in range(lo, hi + 1):
            e = abs(AB[2 * kb + r - cc, cc])
            if e > big:
                big = e
        if big == 0.0:
            big = 1.0
        for cc in range(lo, hi + 1):
            AB[2 * kb + r - cc, cc] /= big
        res[r] = -res[r] / big
        bcol[r] = -bcol[r] / big
        bcol2[r] = -bcol2[r] / big
