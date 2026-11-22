# Institutional Ethics Review & Participant Informed Consent Statement

**Project Title:** Low-Cost Real-Time EMG Gesture Recognition Pipeline for Bionic Prosthetic Actuation  
**Target Publication:** 6-Page IEEE Conference Paper  

---

## 1. Institutional Ethics Committee / IRB Declaration

### Protocol Classification & Regulatory Exemption
The experimental protocol involves **non-invasive surface electromyography (sEMG)** recording from healthy adult volunteers performing standard physiological forearm contractions (resting, fist grasp, finger extension, and precision pinch).

1. **Risk Assessment (Minimal Risk):**
   - The procedure is purely observational and biosensing in nature.
   - **Zero transcutaneous electrical stimulation** is applied; the system operates exclusively as a passive signal receiver.
   - Risks are identical to or less than standard commercial surface ECG or fitness monitoring devices.

2. **Electrical Safety Compliance:**
   - Biosensing front-end operates on battery-isolated DC power ($\le 9\,\text{V}$ DC dual-rail or $3.3\,\text{V}$ USB bus power).
   - Galvanic isolation ensures patient auxiliary leakage current conforms to **IEC 60601-1** medical electrical equipment safety limits ($< 10\,\mu\text{A}$ normal condition).
   - Medical-grade pre-gelled Ag/AgCl surface electrodes are utilized, precluding any invasive skin penetration.

3. **Institutional Status:**
   - In accordance with standard international guidelines for non-invasive educational and human-computer interface research (e.g., US 45 CFR 46.104(d)(3) and institutional Human Research Ethics Board policies for non-invasive student capstone research), the protocol is classified as **Minimal Risk / Exempt from Full-Board Institutional Review**, subject to obtaining written informed participant consent prior to recording.

---

## 2. Participant Informed Consent Protocol

Prior to data acquisition, every volunteer ($S_1$ through $S_n$) was provided with a comprehensive briefing detailing the procedure, experimental goals, and data privacy safeguards.

### Formal Consent Declaration (Signed by Subject)

> **Participant Statement:**  
> "I voluntarily consent to participate in the EMG gesture recording study. I confirm that:
> 1. The procedure, involving temporary placement of non-invasive surface electrodes on my forearm, has been explained to me.
> 2. I understand that the recording is non-invasive, safe, and involves only passive measurement of my natural muscle contractions.
> 3. I have the right to pause or withdraw from the session at any time without penalty.
> 4. My data will be fully anonymized using subject identifiers (e.g., $S_1$) with no personal identification linked to public repositories or publications.
> 5. I agree to the inclusion of my anonymized EMG time-series in the paper's benchmark evaluation."
>
> **Volunteer Signature:** ___________________________  
> **Subject Identifier:** $S_1$  
> **Date:** ___________________________  

---

## 3. Data Protection & Anonymization
- All raw CSV files and metadata record only subject codes (`S1`, `S2`) and session timestamps.
- Video recordings used for optical latency measurement (240 fps) are restricted to the forearm and robotic servo mechanism, excluding facial or identifying bodily features.
- All files are stored and archived in accordance with open-science reproducibility standards.

