/* 담금질 계획 탐색 (2026-12-16). anneal.py 가 처음 쓸 때 컴파일해서 부른다.
 *
 * sim1 = sweep_model.simulate, plan_J = plan_sweep.robust_score 와 같은 계산 (anneal.py 가 결과 J 를 Python 으로 다시 계산해 확인한다).
 * 상수는 여기 두지 않고 Conf 로 모두 받는다. 모델을 바꾸면 sweep_model.py 와 sim1 을 같이 고친다.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int x0, x1, h; } Sweep;   /* h: 깎는 높이 후보 번호 */

typedef struct {
    int n, wall0, ev0, ev1;      /* 지도 칸 수, 첫 칸 x, σ 를 보는 칸 범위(포함) */
    int m, nh, max_n, xn, xf;    /* 가정 수, 높이 후보 수, 쓸기 최대 수, 쓸기 x 범위 */
    double T, wall_top, pile_h, pile_slope, lost_w, time_w;
    double temp0, temp1;         /* 처음·끝 온도 */
    const double *cut, *cap;     /* [h * m + 가정] 실제 깎이는 높이, 한 번 상한 */
    const double *eff;           /* [가정] 구멍 채움 비율 */
} Conf;

typedef unsigned long long u64;
static double rnd(u64 *r) { *r ^= *r << 13; *r ^= *r >> 7; *r ^= *r << 17; return (*r >> 11) * (1.0 / 9007199254740992.0); }
static int pick(u64 *r, int n) { return (int)(rnd(r) * n); }

static double sim1(double *g, const Conf *c, int x0, int x1, double cut, double cap, double eff)
{
    int d = x1 < x0 ? -1 : 1;
    double lost = 0, carry = 0, fill_to = cut < c->T ? cut : c->T;
    for (int x = x0; x != x1 + d; x += d) {
        int i = x - c->wall0;
        if (i < 0 || i >= c->n) continue;
        if (g[i] > cut) {
            carry += g[i] - cut;
            g[i] = cut;
            if (carry > cap) { lost += carry - cap; carry = cap; }
        } else if (g[i] < fill_to && carry > 0) {
            double f = fmin(fill_to - g[i], carry) * eff;
            g[i] += f;
            carry -= f;
        }
    }
    for (double h = c->pile_h; carry > 0.01; h += 0.5) {   /* 끝에서 날 앞으로 쏟음 */
        for (int n = 0; carry > 0.01; n++) {
            int i = x1 + d * (n + 1) - c->wall0;
            if (i < 0 || i >= c->n) { lost += carry; carry = 0; break; }
            double lim = cut + h - c->pile_slope * n;
            if (g[i] >= lim) break;
            double f = fmin(carry, lim - g[i]);
            double over = g[i] + f - fmax(g[i], c->wall_top);
            if (over > 0) lost += over;
            g[i] += f;
            carry -= f;
        }
    }
    return lost;
}

/* 합 순서만 바꿔 빠르게 (차이 1e-14). sim1 에는 쓰지 않는다: 반올림 차이로 모래가 멈추는 칸이 달라져 J 가 0.09 까지 달라졌다 (2026-12-16) */
__attribute__((optimize("fast-math")))
static double sigma(const double *g, const Conf *c)
{
    double m = 0, q = 0;
    int n = c->ev1 - c->ev0 + 1;
    for (int i = c->ev0; i <= c->ev1; i++) m += g[i];
    m /= n;
    for (int i = c->ev0; i <= c->ev1; i++) q += (g[i] - m) * (g[i] - m);
    return sqrt(q / n);
}

/* g[k]: 쓸기 k 개를 한 뒤의 지도 (가정 m 장), lost[k], t[k]: 그때까지 잃은 양 합·시간 */
typedef struct { double *g, *lost, *t; } Hist;

/* from 번째 쓸기부터 다시 계산한 J. 앞부분 지도는 그대로 쓴다 */
static double run(Hist *h, const Conf *c, const Sweep *p, int from, int n)
{
    size_t z = (size_t)c->m * c->n;
    for (int k = from; k < n; k++) {
        double *g = h->g + (k + 1) * z, lost = 0;
        memcpy(g, h->g + k * z, z * sizeof(double));
        for (int a = 0; a < c->m; a++)
            lost += sim1(g + (size_t)a * c->n, c, p[k].x0, p[k].x1, c->cut[p[k].h * c->m + a], c->cap[p[k].h * c->m + a], c->eff[a]);
        h->lost[k + 1] = h->lost[k] + lost;
        h->t[k + 1] = h->t[k] + abs(p[k].x1 - p[k].x0) / 10.0 + 20.0;
    }
    double s = 0;
    for (int a = 0; a < c->m; a++) s += sigma(h->g + n * z + (size_t)a * c->n, c);
    return (s + c->lost_w * h->lost[n]) / c->m + c->time_w * h->t[n];
}

static int hist_new(Hist *h, const Conf *c, const double *g0)
{
    size_t z = (size_t)c->m * c->n;
    h->g = malloc((c->max_n + 1) * z * sizeof(double));
    h->lost = calloc(c->max_n + 1, sizeof(double));
    h->t = calloc(c->max_n + 1, sizeof(double));
    if (!h->g || !h->lost || !h->t) return 0;
    for (int a = 0; a < c->m; a++) memcpy(h->g + (size_t)a * c->n, g0, c->n * sizeof(double));
    return 1;
}

static void hist_free(Hist *h) { free(h->g); free(h->lost); free(h->t); }

/* p(*n 개)에서 출발해 가장 좋은 계획을 p, *n 에 담고 J 를 돌려준다 (-1 = 메모리 부족). *stop 이 1 이 되면 그때까지 가장 좋은 것으로 끝낸다.
 * 바꾸기 비율은 plan_sweep 의 search 와 같음: 끝점 50 %, 높이 15 %, 빼기 15 %, 넣기 20 % */
double anneal(const double *g0, const Conf *c, long iters, u64 seed, volatile const int *stop, Sweep *p, int *n, long *done)
{
    static const int DX[6] = {-20, -10, -5, 5, 10, 20};
    size_t z = (size_t)c->m * c->n;
    int np = (c->xf - c->xn) / 5 + 1, bn = *n;
    u64 r = 88172645463325252ULL ^ ((seed + 1) * 0x9E3779B97F4A7C15ULL);
    Hist P = {0}, Q = {0};
    Sweep *b = malloc(c->max_n * sizeof(Sweep)), *q = malloc(c->max_n * sizeof(Sweep));
    double J = -1, bJ = -1, temp = c->temp0;
    long it = 0;
    if (!b || !q || !hist_new(&P, c, g0) || !hist_new(&Q, c, g0)) goto end;
    for (int i = 0; i < 20; i++) rnd(&r);
    J = bJ = run(&P, c, p, 0, *n);
    memcpy(b, p, bn * sizeof(Sweep));
    for (it = 0; it < iters; it++) {
        if ((it & 255) == 0) {
            if (*stop) break;
            temp = c->temp0 * pow(c->temp1 / c->temp0, (double)it / iters);
        }
        int m = *n, i;
        double o = rnd(&r);
        memcpy(q, p, m * sizeof(Sweep));
        if (o < 0.5) {
            i = pick(&r, m);
            int *x = rnd(&r) < 0.5 ? &q[i].x0 : &q[i].x1;
            *x += DX[pick(&r, 6)];
            if (*x < c->xn) *x = c->xn;
            if (*x > c->xf) *x = c->xf;
            if (abs(q[i].x1 - q[i].x0) < 20) continue;
        } else if (o < 0.65) {
            i = pick(&r, m);
            q[i].h = pick(&r, c->nh);
        } else if (o < 0.8 && m > 1) {   /* 마지막 하나는 남김 */
            i = pick(&r, m);
            memmove(q + i, q + i + 1, (m - i - 1) * sizeof(Sweep));
            m--;
        } else if (o >= 0.8 && m < c->max_n) {
            int x0 = c->xn + 5 * pick(&r, np), x1 = c->xn + 5 * pick(&r, np);
            if (abs(x1 - x0) < 20) continue;
            i = pick(&r, m + 1);
            memmove(q + i + 1, q + i, (m - i) * sizeof(Sweep));
            q[i] = (Sweep){x0, x1, pick(&r, c->nh)};
            m++;
        } else continue;
        memcpy(Q.g + i * z, P.g + i * z, z * sizeof(double));
        Q.lost[i] = P.lost[i];
        Q.t[i] = P.t[i];
        double j = run(&Q, c, q, i, m);
        if (j >= J && rnd(&r) >= exp((J - j) / temp)) continue;   /* 나빠진 것도 온도만큼의 확률로 받아들임 */
        J = j;
        *n = m;
        memcpy(p, q, m * sizeof(Sweep));
        memcpy(P.g + i * z, Q.g + i * z, (m - i + 1) * z * sizeof(double));
        memcpy(P.lost + i, Q.lost + i, (m - i + 1) * sizeof(double));
        memcpy(P.t + i, Q.t + i, (m - i + 1) * sizeof(double));
        if (J < bJ) { bJ = J; bn = m; memcpy(b, p, m * sizeof(Sweep)); }
    }
    memcpy(p, b, bn * sizeof(Sweep));
    *n = bn;
end:
    *done = it;
    hist_free(&P);
    hist_free(&Q);
    free(b);
    free(q);
    return bJ;
}

/* 강화학습용 (rl_plan.py): 계획 b 마다 쓸기 하나를 가정 m 장 지도에 적용. g [B][m][칸]. lost += 평균 잃은 양, sig = 평균 σ. act[b] = 0 이면 건너뜀 */
void apply_batch(double *g, const Conf *c, int B, const Sweep *p, const int *act, double *lost, double *sig)
{
    for (int b = 0; b < B; b++) {
        if (!act[b]) continue;
        double l = 0, s = 0;
        for (int a = 0; a < c->m; a++) {
            double *h = g + ((size_t)b * c->m + a) * c->n;
            l += sim1(h, c, p[b].x0, p[b].x1, c->cut[p[b].h * c->m + a], c->cap[p[b].h * c->m + a], c->eff[a]);
            s += sigma(h, c);
        }
        lost[b] += l / c->m;
        sig[b] = s / c->m;
    }
}
