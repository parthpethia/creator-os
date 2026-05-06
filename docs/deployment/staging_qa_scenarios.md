# CreatorOS Staging QA Scenarios & Verification

This document supersedes generic checklists by providing end-to-end user scenarios designed to validate CreatorOS staging integrity, mobile usability, and baseline AI purity before beta testers are onboarded.

---

## 1. Scenario-based Workflows

### Scenario A: New Creator Onboarding & Voice Discovery
**Goal:** Verify a cold-start user can establish their Creator DNA without friction.
1. **Sign Up:** Create a new account with email/password. Verify the session persists.
2. **Upload Scripts:** Paste raw text into the DNA extractor. Submit.
3. **Processing Verification:** Wait for processing to complete. Ensure the UI gracefully transitions from "processing" to displaying the extracted DNA profile.
4. **Data Integrity Check:** Refresh the page. Verify the `creator_profiles` data re-loads from the database continuity endpoint rather than dropping the session state.

### Scenario B: Idea Generation & Comparison
**Goal:** Ensure the strategic recommendation loop works seamlessly.
1. **Idea Generation:** Navigate to Idea Lab. Generate 3 short-form ideas.
2. **Save & Select:** Save an idea. Select it to transition into Script Studio.
3. **Comparative Generation:** In Script Studio, trigger a comparison run (4 variants).
4. **State Persistence:** Refresh the browser mid-generation. The comparison session (`status = 'generating'`) should resume or reset safely without leaving orphaned loading states.
5. **Selection:** Choose the "performance_optimized" variant, providing a quick text reason. Verify it writes correctly to `script_comparisons.selected_variant_id`.

---

## 2. Baseline Purity QA

**Goal:** Ensure the AI doesn't inject unsolicited formatting, emojis, or styles into the baseline script variant.

1. **Trigger Baseline Generation:** Create a script in "Baseline" mode.
2. **Content Verification:**
   - [ ] **No Unrequested Emojis:** The script should not contain emojis unless the user's Creator DNA explicitly lists them as a heavy trait.
   - [ ] **No Generic Hashtags:** The script should not contain #fyp, #viral, or similar tags.
   - [ ] **Voice Match Only:** The vocabulary and sentence structure must strictly mirror the uploaded source texts, lacking "AI-isms" (e.g., "In a world where...", "Here are 3 things...").
3. **Database Check:** Query `comparison_variants` for the `baseline` mode variant. The `is_baseline_pure` flag should be accurately reflecting purity logic (or at least, the manual check above must pass).

---

## 3. Mobile Usability Verification (Beyond Layout)

**Goal:** Verify that CreatorOS is not just responsive, but completely usable and comfortable on a mobile device (iOS Safari/Android Chrome).

1. **Tap Targets:** Open the dashboard on a mobile device. Are all buttons (especially in the Idea Lab and Script Studio) at least 44x44px? Is there adequate spacing to prevent mis-taps?
2. **Keyboard Behaviors:** 
   - Tap into the text editor for the script.
   - Does the software keyboard obscure the text being written? (Verify auto-scroll into view).
   - Is the keyboard type correct? (Standard text keyboard, no auto-capitalization where inappropriate).
3. **Comparative Workflow on Mobile:**
   - Trigger a 4-variant script comparison.
   - How are the 4 scripts presented on a narrow screen? (They should be a horizontal swipe carousel or stacked cleanly, not squished side-by-side).
   - Is the "Select Variant" button clearly visible without excessive scrolling?
4. **Modals and Overlays:** Open any settings or dropdowns. Do they trap scroll properly? Can they be dismissed easily by tapping outside?

---

## 4. Founder Reality Audit

**Goal:** A final subjective gut-check before allowing real creators onto the platform. Ask yourself these questions honestly:

- **Does this feel trustworthy?** Is the loading state reassuring? Are errors handled gracefully without breaking the user's flow or losing their text?
- **Does the AI feel honest?** Are the "predicted reach" and "predicted resonance" scores presented as realistic estimates rather than guaranteed gamified numbers? If the baseline is bad, does the UI admit it?
- **Would creators trust this right now?** If a creator pasted their best performing script, would they be insulted by the extracted DNA, or impressed by its accuracy? 

*If the answer to any of these is "No" or "Maybe", do not proceed to beta. Fix the core loop.*
