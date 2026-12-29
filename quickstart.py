import os
from neoma_pcam import PCAMClient

# Set PCAM_RAPIDAPI_KEY (Free 2,000 calls/mo) or test directly against live gateway
api_key = os.getenv("PCAM_RAPIDAPI_KEY")
client = PCAMClient(api_key=api_key) if api_key else PCAMClient(base_url="https://api.neoma-pcam.com/docs")

res = client.solve_equilibrium(flux_potential_v=1.2, state_scalars=[0.4, 0.8, 1.1])
print("Damping Regime:", res.get("damping_regime"))
print("Measured Settling (us):", res.get("measured_us"))
print("Hardware Attestation Seal:", res["hardware_seal_id"])
