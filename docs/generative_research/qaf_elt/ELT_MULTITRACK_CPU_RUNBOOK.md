# ELT multi-track CPU v0.1 — 2026-12-06
The user reported v3.2 reversal MAE 2.747166195836181 degrees vs 2.825020669086573, all six validation IDs improved, 4.631s wall. Orientation features were shrunk to zero. No exclusive QAF advantage. See M01_V32_DEVELOPMENT_RESULTS_2026_12_06.json. Repeated validation is exploratory. Keep test untouched.
Run elt_multitrack_cpu.py with existing clean manifest and CMU checkout, NumPy, one BLAS thread. --smoke first. No Azure ML jobs or GPU. Three real-data objectives: angle, velocity/acceleration and angular jerk. The latter are proxies, not sport/contact/visual validation. Derivative errors are finite differences of wrapped angular residual, degrees per sample order at 30Hz; wrap branch crossings can inflate them, so no physical jerk claim. Ridge specialists trained on 16 IDs; reversal fitted on update and probe; same four probe IDs select finite per-context expert tables, six validation IDs report all results. Context table uses reversal and signed wedge with missing category; classical identical-information solver is equivalent. Joint objective averages four metrics normalized by fixed .25 probe errors. No Hamiltonian, TDVP or full APS. Save weights, policies and report. 
Seven synthetic two-output regressions (textile oscillator, camera, prosody, music, graphics, typography, narrative) are pipeline exercises with invented labels and polynomial interaction controls; their design favors interaction features and cannot establish real-world advantage. They do NOT train audio, video, language models, fonts, rendering, or cloth dynamics beyond a toy oscillator. Report separate. 
Real next data gates:
01 motion: CMU, actor/rights/near-duplicate review and holdout.
02 biomechanics: sport labels, FK positions, real athlete/session split; GenAI-MVS prior candidate.
03 contact: BVH forward kinematics, ground calibration, annotated contacts, compare IK.
04 textile: Blender simulated and separately authorized garment videos, material parameters.
05 visual continuity: authorized grouped MP4, identity/garment/scene labels, temporal metrics.
06 camera: Blender rendered scenes with camera trajectories and framing labels.
07 voice: authorized speech (OpenSLR72 candidate; verify terms), speaker split, measured F0/duration, WER/MOS.
08 music: licensed or original MIDI/audio, song-level split, alignment/beat metrics.
09 graphics: generated animations with actual keyframes/rendering, human comprehension.
10 typography: OFL fonts with per-family license, actual raster layout metrics.
11 narrative: consented/constructed scene preferences, human evaluation; not private chat.
12 neural video: existing train_video_dataset.py, rights-reviewed grouped clips, enable QAF context only in explicit matched ablation; microtrainer not cinema-quality.
Do not download or publish personal media without rights review; repository has MP4 assets but presence is not authorization. Use original/authorized data only. Do not assume Azure credits coverage. No auto-deployment.
