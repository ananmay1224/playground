"""Hit rate, information coefficient, R² and sample-size arithmetic for docs/research/lit-limits.md."""
import math, random
from statistics import NormalDist
N=NormalDist()
def rho_from_hit(p): return math.sin(math.pi*(p-0.5))
def hit_from_rho(r): return 0.5+math.asin(r)/math.pi
print("hit -> IC(cont) -> sign-sign corr -> per-bet SR (sign position) -> R2")
for p in [0.5085,0.51,0.519,0.52,0.53,0.55,0.58]:
    r=rho_from_hit(p); print(f"{p:.4f}  IC={r:.4f}  signIC={2*p-1:.4f}  perbetSR={r*math.sqrt(2/math.pi):.4f}  R2={r*r*100:.3f}%")
print("\nGKX R2 -> IC -> hit")
for R2 in [0.0016,0.004,0.0052,0.007]:
    r=math.sqrt(R2); print(f"R2={R2*100:.2f}% IC={r:.3f} hit={hit_from_rho(r):.4f}")
print("\nFundamental law IR = IC*TC*sqrt(12*Neff)")
for IC in [0.027,0.03,0.05,0.063]:
  for Neff in [45,20,10,5]:
    for TC in [1.0,0.8]:
      IR=IC*TC*math.sqrt(12*Neff); yrs=(2/IR)**2
      print(f"IC={IC} Neff={Neff} TC={TC}: IR={IR:.2f} years_for_t2={yrs:.1f}")
print("\nNeff = N/(1+(N-1)rho)")
for rho in [0,0.02,0.05,0.1,0.2]:
    print(rho, round(45/(1+44*rho),1))
print("\nCalls needed: binomial, 52 vs 50, two-sided 5%")
for p in [0.51,0.52,0.53,0.55]:
    d=p-0.5
    n50=(1.96*0.5/d)**2
    n80=((1.96*0.5+0.8416*math.sqrt(p*(1-p)))/d)**2
    print(f"p={p}: n(50% power)={n50:.0f}  n(80% power)={n80:.0f}")
print("\nDesign effect: deff = 1+(m-1)*icc, m=calls per month")
for m in [45,57]:
  for icc in [0.01,0.02,0.05,0.1,0.2]:
    deff=1+(m-1)*icc; print(f"m={m} icc={icc}: deff={deff:.2f}  n80(52%)={4897*deff:.0f} months80={4897*deff/m:.0f}")
print("\nbrief: 50.85% of 10628 z(indep)", 0.0085/(0.5/math.sqrt(10628)))
for deff in [2,4,8]:
    z=0.0085/(0.5/math.sqrt(10628/deff)); print(deff, round(z,2), round(2*(1-N.cdf(z)),3))
print("\nhit-indicator correlation when two returns correlate rho_r and calls have same sign: (2/pi)asin(rho_r)")
for rr in [0.1,0.2,0.3,0.5]: print(rr, round(2/math.pi*math.asin(rr),3))
print("\nportfolio hit rate = Phi(SR_period)")
for SRa,per in [(2.97,252),(0.5,12),(1.0,12),(1.35,12)]:
    print(SRa,per, round(N.cdf(SRa/math.sqrt(per)),3))
print("\nCampbell-Thompson style: proportional gain ~ (1+R2/S2)/(1-R2)-1")
for Sa in [0.4,0.5]:
  S=Sa/math.sqrt(12)
  for R2 in [0.001,0.005,0.01]:
    print(Sa,R2, round((1+R2/S**2)/(1-R2)-1,3), "timed SR_ann", round(math.sqrt((S**2+R2)/(1-R2))*math.sqrt(12),3))
# simulation check of arcsin formula
random.seed(1); r=0.03; n=400000; h=0
for _ in range(n):
    x=random.gauss(0,1); y=r*x+math.sqrt(1-r*r)*random.gauss(0,1); h+= (x>0)==(y>0)
print("\nsim hit for rho=0.03:", h/n, "formula", hit_from_rho(0.03))
