# edge/adaptive.py
# Utility engine AITS-Edge (tesis).
#
# U = w_m*Motion + w_q*Quality + w_a*Age + w_f*FeedbackNeed - w_c*NetworkCost
# Semua komponen dinormalisasi ke [0,1] agar bobot bermakna.
# Utility dipetakan ke aksi transmisi: SKIP / LOW / MEDIUM / HIGH.
#
# Anti-starvation: bila terlalu lama tidak mengirim (force_interval_s),
# aksi dipaksa MEDIUM agar deteksi tidak berhenti saat network cost tinggi.
#
import time

import numpy as np

ACTIONS = {
    "SKIP": None,
    "LOW": {"res": "320p", "quality": 40},
    "MEDIUM": {"res": "640p", "quality": 70},
    "HIGH": {"res": "1280p", "quality": 85},
}

# Bobot mengikuti proposal resmi (proposal_laporan_aits_edge...md §5.1).
DEFAULT_WEIGHTS = {
    "motion": 0.35,
    "quality": 0.15,
    "age": 0.15,
    "feedback": 0.25,
    "cost": 0.10,
}

# Ambang dikalibrasi pada trace kalibrasi TERPISAH dari trace evaluasi
# (tools/calibrate_policy.py, trace_cal seed 7): idle utility p50=.165,
# active p10=.158/p50=.360; balanced accuracy .887 pada data kalibrasi.
# Trace evaluasi (seed 42) tidak dipakai saat memilih ambang -> tidak ada leakage.
# Ambang terkalibrasi untuk Event Recall 100% (tools/tune_event_recall.py)
DEFAULT_THRESHOLDS = {"SKIP": 0.15, "LOW": 0.16, "MEDIUM": 0.18}

DEFAULT_PARAMS = {
    # Dikalibrasi pada trace kalibrasi terpisah (trace_cal, seed 7) dengan
    # tools/calibrate_motion.py: idle p95=0.412, active p90=8.011.
    # Nilai 8.0 membuat gerak aktif berskala ~1.0 dan idle ~0.05.
    "motion_threshold": 8.0,
    # quality_ref dikalibrasi dari 15 gambar uji pada ukuran analisis kanonik
    # 640x360 (lihat tools/calibrate.py): p50=794, p90=3398.
    # Nilai lama 100 membuat Quality selalu jenuh di 1.0 sehingga komponen ini
    # tidak lagi membedakan frame dan bobot w_q kehilangan makna.
    "quality_ref": 3400.0,
    # conf_ref: confidence tertinggi yang realistis dicapai model ini (~0.63).
    # Dipakai menormalkan FeedbackNeed. Tanpa ini, rumus (1 - max_conf)
    # mengasumsikan model bisa mencapai conf 1.0; pada model ini conf jarang
    # melewati 0.3 sehingga FeedbackNeed selalu ~1.0 dan SKIP mustahil.
    "conf_ref": 0.63,
    "age_max_s": 5.0,          # sejak kirim terakhir yang dianggap "sangat tua"
    "rtt_ref_ms": 500.0,       # RTT yang dianggap "jaringan sangat buruk"
    "force_interval_s": 5.0,   # anti-starvation: kirim paksa MEDIUM
    # --- ablation / pembanding (RQ1 & RQ2 proposal) ---
    # policy "utility" : perilaku AITS-Edge penuh (default).
    # policy "motion"  : pembanding motion-only (RQ1) -- abaikan quality/age/
    #                    feedback/cost, aksi ditentukan skor Motion saja.
    "policy": "utility",
    # use_feedback False -> ablation RQ2: controller hanya memakai sinyal lokal
    # (network/content), detection feedback dari cloud diabaikan.
    "use_feedback": True,
}


def _clip01(x):
    return float(max(0.0, min(1.0, x)))


def _laplacian_variance(gray: np.ndarray) -> float:
    """Varians Laplacian (ukuran ketajaman) dengan numpy murni."""
    g = gray.astype(np.float32)
    p = np.pad(g, 1, mode="edge")
    lap = (
        4.0 * p[1:-1, 1:-1]
        - p[:-2, 1:-1]
        - p[2:, 1:-1]
        - p[1:-1, :-2]
        - p[1:-1, 2:]
    )
    return float(lap.var())



class UtilityEngine:
    """
    Menyimpan state antar-frame (frame sebelumnya, waktu kirim terakhir,
    RTT terakhir, feedback server terakhir) dan menghasilkan aksi transmisi.
    """

    def __init__(self, weights=None, thresholds=None, params=None):
        self.weights = dict(DEFAULT_WEIGHTS)
        if weights:
            self.weights.update(weights)
        self.thresholds = dict(DEFAULT_THRESHOLDS)
        if thresholds:
            self.thresholds.update(thresholds)
        self.params = dict(DEFAULT_PARAMS)
        if params:
            self.params.update(params)

        self.reset()

    def reset(self):
        """Kembalikan state antar-frame ke awal (untuk sweep / run baru)."""
        self.frame_id = 0
        self.prev_gray = None
        self.last_send_time = None      # time.monotonic() saat kirim sukses terakhir
        self.last_rtt_ms = None
        self.has_feedback = False       # belum ada respons server sejak awal
        self.last_feedback = {
            "max_conf": 0.0,
            "num_objects": 0,
            "changed": False,
            "request_refresh": False,
        }

    def config_signature(self) -> str:
        """String ringkas bobot+ambang untuk kolom CSV / nama run sweep."""
        w = self.weights
        t = self.thresholds
        return (f"w=[m:{w['motion']:.2f},q:{w['quality']:.2f},a:{w['age']:.2f},"
                f"f:{w['feedback']:.2f},c:{w['cost']:.2f}] "
                f"t=[S:{t['SKIP']:.2f},L:{t['LOW']:.2f},M:{t['MEDIUM']:.2f}]")


    # ---------- komponen utility (semua di [0,1]) ----------

    def motion_score(self, gray: np.ndarray) -> float:
        if self.prev_gray is None:
            self.prev_gray = gray
            return 1.0  # frame pertama dianggap penting
        diff = np.mean(np.abs(
            gray.astype(np.int16) - self.prev_gray.astype(np.int16)
        ))
        self.prev_gray = gray
        return _clip01(diff / self.params["motion_threshold"])

    def quality_score(self, gray: np.ndarray) -> float:
        return _clip01(_laplacian_variance(gray) / self.params["quality_ref"])

    def age_score(self, now: float) -> float:
        if self.last_send_time is None:
            return 1.0
        return _clip01((now - self.last_send_time) / self.params["age_max_s"])

    def feedback_need_score(self) -> float:
        """
        Seberapa besar server "butuh" citra baru.

        Skala dinormalkan terhadap conf_ref (confidence realistis maksimum model),
        bukan terhadap 1.0. Alasannya: rumus (1 - max_conf) mengasumsikan model
        bisa mencapai conf 1.0. Pada model ini conf p50 hanya ~0.29 dan p90 ~0.57,
        sehingga (1 - max_conf) selalu ~0.7-1.0 -> FeedbackNeed selalu tinggi ->
        aksi SKIP tidak pernah mungkin. Dengan normalisasi ini:
          conf == conf_ref  -> need 0.0 (server sudah yakin, tak perlu frame baru)
          conf == 0         -> need 1.0 (server buta, butuh frame)
        """
        # Ablation RQ2: controller tanpa detection feedback (hanya sinyal lokal).
        if not self.params.get("use_feedback", True):
            return 0.0

        # Cold start: belum ada feedback -> nilai netral (jangan paksa kirim).
        if not self.has_feedback:
            return 0.50

        f = self.last_feedback
        conf_ref = max(1e-6, float(self.params.get("conf_ref", 1.0)))

        if f["num_objects"] == 0:
            # Tidak ada deteksi: max_conf pasti 0, sehingga rumus (1 - conf/conf_ref)
            # akan menghasilkan 1.0 dan menimpa floor. Padahal conf=0 di sini
            # berarti "tidak ada objek", BUKAN "server sangat tidak yakin".
            # Pakai nilai konservatif sedang: tetap kirim, tapi tidak memaksa
            # terus-menerus (ini yang membuat SKIP mungkin saat scene sepi).
            need = 0.60
        else:
            # Normalisasi: makin yakin server, makin kecil kebutuhan frame baru.
            need = _clip01(1.0 - (f["max_conf"] / conf_ref))

        if f["changed"]:
            need = max(need, 0.80)                   # hasil berubah -> konfirmasi
        if f["request_refresh"]:
            need = max(need, 0.90)                   # server minta refresh eksplisit
        return _clip01(need)

    def network_cost_score(self) -> float:
        if self.last_rtt_ms is None:
            return 0.30                              # netral sebelum ada pengukuran
        return _clip01(self.last_rtt_ms / self.params["rtt_ref_ms"])

    # ---------- keputusan ----------

    def decide(self, gray: np.ndarray, now: float = None):
        """return: (action, state_dict)"""
        now = now if now is not None else time.monotonic()
        self.frame_id += 1

        motion = self.motion_score(gray)
        quality = self.quality_score(gray)
        age = self.age_score(now)
        feedback = self.feedback_need_score()
        cost = self.network_cost_score()

        w = self.weights
        utility = _clip01(
            w["motion"] * motion
            + w["quality"] * quality
            + w["age"] * age
            + w["feedback"] * feedback
            - w["cost"] * cost
        )

        # RQ1: pembanding motion-only. Keputusan hanya dari Motion, tanpa
        # quality/age/feedback/cost -- meniru pendekatan deteksi gerakan klasik.
        policy = self.params.get("policy", "utility")
        if policy == "motion":
            utility = _clip01(motion)

        forced = False
        if (self.last_send_time is not None
                and (now - self.last_send_time) > self.params["force_interval_s"]):
            action = "MEDIUM"
            forced = True
        elif utility < self.thresholds["SKIP"]:
            action = "SKIP"
        elif utility < self.thresholds["LOW"]:
            action = "LOW"
        elif utility < self.thresholds["MEDIUM"]:
            action = "MEDIUM"
        else:
            action = "HIGH"

        state = {
            "motion": round(motion, 4),
            "quality": round(quality, 4),
            "age": round(age, 4),
            "feedback": round(feedback, 4),
            "cost": round(cost, 4),
            "utility": round(utility, 4),
            "forced": forced,
        }
        return action, state

    # ---------- update state ----------

    def record_send(self, now: float, rtt_ms: float):
        self.last_send_time = now
        self.last_rtt_ms = rtt_ms

    def set_feedback(self, resp: dict):
        """Ambil feedback dari respons JSON server /infer."""
        fb = (resp or {}).get("feedback") or {}
        self.last_feedback = {
            "max_conf": float(fb.get("max_conf", 0.0) or 0.0),
            "num_objects": int(fb.get("num_objects", 0) or 0),
            "changed": bool(fb.get("changed", False)),
            "request_refresh": bool(fb.get("request_refresh", False)),
        }
        self.has_feedback = "max_conf" in fb or "num_objects" in fb
