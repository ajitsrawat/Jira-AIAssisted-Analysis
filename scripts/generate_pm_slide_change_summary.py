from docx import Document
from docx.shared import RGBColor


out_path = r"C:\ASRAWAT\WORK\CODE\CSCF\.cursor\generated\Persistence_Manager_Slide_by_Slide_Change_Summary.docx"

# (slide, change_type, summary, issues/gaps, status)
rows = [
    ("1",  "Nokia template slide 1 (title page)",
           "Nokia layout '3 O Blue green 2'. Title = 'Persistence Manager', author = 'R&R Team'. Document-ID placeholder cleared.",
           "None", "Correct"),
    ("2",  "Introductory subtitle slide",
           "Nokia '1.2 Title' layout. Subtitle = 'Aligned with current ims_common/pm implementation'.",
           "None", "Correct"),
    ("3",  "Updated: General purpose",
           "Reworded to current PM behavior: lifecycle management, convertible-context aggregation, SAPI commit boundary, dual-node replication, cache/threshold protection, datastore (prefetch + delayed-write) integration.",
           "None",
           "Correct — verified in Persistence.cxx / PMConfig.cxx"),
    ("4",  "Updated: Storage media",
           "4 current backends: TSP (persistent), SDL/State DB for non-RTP types (guarded by IcmIsPrefetchEnabled + IcmIsDispatcherSeperated + is_ctx_non_rtp), volatile serialized (in-memory), filesystem simulation (MODULETEST_SUPPORT build flag).",
           "None",
           "Correct — verified in PersistenceScopes::create_persistence_plugin()"),
    ("5",  "Updated: Plug-in concept",
           "TSP or SDL plugin selected at runtime for PM_STORAGE_PERSISTENT scope. Volatile serialized, moduletest, and convertible plugins listed correctly.",
           "None",
           "Correct — verified in PersistenceScopes.cxx"),
    ("6",  "Updated: Commit concept",
           "Buffer -> prepare_commit() -> commit() flow; rollback() cancels pending changes; immediate-commit path via set_immediate_commit() / process_immediate_commit().",
           "None",
           "Correct — verified in Persistence.cxx"),
    ("7",  "Updated: Context caching",
           "PersistenceCache with configurable size and invalidation duration (m_cache_invalidation_duration in PMConfig). Lifetime independent of transition cycle.",
           "None",
           "Correct — verified in PersistenceCache.h / PMConfig.h"),
    ("8",  "Updated: Overflow / threshold behavior",
           "Create/update/emergency levels enforced in TspCtx. Volatile-serialized scope tracks threshold via m_volatile_ctx_threshold_factor. Warnings/exceptions raised when exceeded.",
           "None",
           "Correct — verified in TspCtx.cxx / PersistencePluginVolatileSerialized.cxx"),
    ("9",  "Updated: Commit/Rollback mechanism",
           "SAPI is privileged PM user. Applications read directly; commit/rollback are SAPI-only. Changes buffer until SAPI commit phase.",
           "None",
           "Correct — verified in Persistence.cxx"),
    ("10", "Updated: TSP Cluster",
           "Master/backup CE mapping, replication via cluster interconnect, virtual-to-real CTX type mapping per CE node (mCE1/mCE2 in PersistenceScopes).",
           "None",
           "Correct — verified in PersistenceScopes.cxx / PersistencePluginTspContext.cxx"),
    ("11", "Updated: Failover scenario",
           "BACKUP becomes PRIMARY receiver in backup alias group when MASTER is down; messages handled by BACKUP until MASTER recovery.",
           "None",
           "Correct"),
    ("12", "Preserved: CE1/CE2 cluster mapping diagram (normal operation)",
           "Full-slide visual image exported from original slide 11 — shows virtual CTX 402 mapped to real TSP CTX 123 (CE1 master) / 122 (CE2 backup) in normal operation.",
           "Slide title was lost during rebuild (blank Nokia layout). Should add title 'TSP CTX Mapping - Normal Operation' to the slide.",
           "Minor gap — missing title"),
    ("13", "Preserved: CE1/CE2 cluster mapping diagram (CE1 outage)",
           "Full-slide visual image exported from original slide 12 — shows context mapping during CE1 outage scenario.",
           "Slide title was lost during rebuild. Should add title 'TSP CTX Mapping - CE1 Outage'.",
           "Minor gap — missing title"),
    ("14", "Updated: What gets lost",
           "Volatile data loss (pending transactions, compartments, security associations) and async replication lag for persistent contexts.",
           "None",
           "Correct"),
    ("15", "Updated: Dialog context aggregation",
           "Aggregation via Aggregate.cxx / AggregatedPartition.cxx; reduces TSP access; uses convertible contexts for optimized handling.",
           "None",
           "Correct — verified in Aggregate.cxx"),
    ("16", "Updated: Compression of contexts",
           "Deflate and lzma compression plugins confirmed present (CompressionAlgorithmPluginDeflate.cxx, CompressionAlgorithmPluginLzma.cxx).",
           "None",
           "Correct — source files confirmed"),
    ("17", "Updated: Other parts of subsystem",
           "Danalyser (INVITE/SUBSCRIBE dialog info), ctxtool (general-purpose read/write/list raw TSP contexts), CtxWriteTool (specifically writes SCSCF reg/index contexts), reganalyser, lcrtool, memorytool, libserialization, libsersipmsg.",
           "Slide groups ctxtool and CtxWriteTool together with '/' which may confuse readers. They are distinct tools: ctxtool is a general raw-context inspector; CtxWriteTool specifically writes SCSCF registration/index contexts. Should separate descriptions.",
           "Minor gap — tools conflated"),
    ("18", "Updated: Implementation paths",
           "Paths updated from legacy /vobs/ims_common/... (ClearCase VOB paths) to current relative paths: inc_brq, pm/include, pm/src, pm/doc, pm/ctxtool, pm/danalyser, pm/reganalyser, pm/lcrtool, pm/memorytool.",
           "None",
           "Correct"),
    ("19", "Updated: Library inventory",
           "libpm, libpm-sim, libpm-rtp, libAggrDlgCtx, libcompression, libserialization, libsersipmsg, libregdbwrapper (Redis/hiredis-based datastore wrapper). All confirmed by .gmk build files.",
           "libpm-sim_noread (a MODULETEST_SUPPORT variant of libpm-sim without read simulation — confirmed in libpm-sim_noread.gmk) is missing from the slide and this summary. Should be added as: 'libpm-sim_noread: module-test variant without read simulation'.",
           "Gap — libpm-sim_noread missing from slide 19"),
    ("20", "Updated: Module testing",
           "Removed outdated /vobs/ims_cscf1/... path references. Updated to 'CSCF moduletest tree' covering libpm-sim, libpm+rtp-sim4pm, aggregation, compression, SIP message serialization.",
           "Module test location is described generically. Actual tests reside under ims_cscf2/test_driver. Could be made more specific if needed.",
           "Minor gap — test path is generic"),
    ("21", "Updated: Initialization flow",
           "create_sapi() -> register context types -> create_sapi_end() -> IcmCtxInit2()/RtpCtxInit2(). Config-driven extra types (ICM, VNF RM, DB endpoint for stateless N+K) conditionally added.",
           "None",
           "Correct — verified in Persistence.cxx init_ctx()"),
    ("22", "Updated: PM usage example",
           "Includes updated: Persistence.h replaces old non-existent PersistenceManager.h. PersistentObjectBaseImpl, register_serializable, register_ctx_type usage is correct.",
           "None",
           "Correct — includes verified against source"),
    ("23", "FIXED: PM usage example cont. (code corrected)",
           "Code corrected to match actual codebase patterns verified in PcscfSaManager.cxx / CtxWriteTool.cxx / Persistence.cxx:\n"
           "1. Object constructed with new MyCls(...) first.\n"
           "2. create_context() return value reassigned to same pointer via static_cast.\n"
           "3. update_context() and remove_context() called with NO arguments (void signatures — operate on object's own envelope/context).\n"
           "4. Code formatted in Consolas font.",
           "Previously: self-referential 'auto pMyClsCtx = pMyClsCtx->create_context(...)' and wrong ctx_id args on update/remove. NOW FIXED.",
           "Fixed in this revision"),
    ("24", "NEW: PM usage example cont. (backup of old slide deck version)",
           "Exact copy of original (incorrect) slide 23 preserved for reference. Title: 'PM usage example - cont. (as per Old slide deck)'. Contains the original self-referential code and incorrect update/remove call signatures.",
           "Intentionally kept as historical reference — not meant to be presented.",
           "Backup — do not present"),
    ("25", "Renamed + expanded: Additional Topics (overview)",
           "Original 'Other items to mention' slide renamed to 'Additional Topics'. Bullet list now acts as an agenda pointing to individual topic slides 26-33.",
           "None",
           "Correct"),
    ("26", "NEW: Context mapping and configuration",
           "Explains CtxTypeMap: runtime-loaded table with per-entry columns (INTERNALID, TSPIDCE1, PERSISTENCESCOPE, ISBACKUPED, ACCESSBOTHTYPE, LIFETIME, CACHEDENTRIES, RESERVE*, COLLATION_ID). PMConfig parameters listed. Loaded at startup via PersistenceScopes.",
           "None",
           "Correct — verified in CtxTypeMap.cxx / PMConfig.cxx"),
    ("27", "NEW: Persistence plug-in selection logic",
           "Details which backend is chosen for each PmStorage enum value. TSP vs SDL conditional logic (IcmIsPrefetchEnabled + IcmIsDispatcherSeperated + is_ctx_non_rtp flags). PersistenceScopes::create_persistence_plugin() is entry point.",
           "None",
           "Correct — verified in PersistenceScopes.cxx"),
    ("28", "NEW: PersistentObject class hierarchy",
           "PersistentObject base + PersistentObjectBaseImpl<T,ctx_type_id> CRTP template. User obligations: serial_id(), serialize(), deserialize(). register_serializable<T>() for dynamic dispatch. register_context_properties() for type wiring.",
           "None",
           "Correct — verified in Persistence.cxx class PersistentObject section"),
    ("29", "NEW: Context names and error handling",
           "Context name derived from ctx_id; max 21 bytes TSP limit (22 with VNF-ID prefix). ExResourceExhaustion, ExPMFailure, base::BaseException hierarchy. PM_THROW / PM_EX / PM_FAILURE macros.",
           "None",
           "Correct — verified in PersistenceExceptions.h / CtxTypeMap.cxx"),
    ("30", "NEW: Special PM users: SAPI and Overload",
           "SAPI: sole caller of prepare/commit/rollback; drives init, NEM config updates. Overload: reads context counts from CtxThresholdShm; RESERVE* columns in CtxTypeMap drive thresholds.",
           "None",
           "Correct — verified in Persistence.cxx / CtxThresholdShm"),
    ("31", "NEW: Dialog aggregation internals",
           "Aggregate + AggregatedPartition + AggregateRebirthHandler. PM_SCOPE_DIALOG_AGGREGATE / PM_CTX_TYPE_RCOM_DIALOG_AGGR. Convertible plugin: objects start volatile, promoted to TSP on first commit. libAggrDlgCtx.",
           "None",
           "Correct — verified in Aggregate.cxx / AggregatedPartition.cxx"),
    ("32", "NEW: Upgradability via SerialId",
           "serial_id() uniquely identifies serialized data format version. Header written in network byte order. dynamic_deserialize() dispatches by serial_id. Enables rolling upgrades. Guidance on incrementing SerialId on format changes.",
           "None",
           "Correct — verified in Persistence.cxx / Serialization.cxx"),
    ("33", "NEW: Envelope lifecycle",
           "Envelope created on every create/update/remove call. Tracks: ctx_type, ctx_id, node_id, status (NO_CONTEXT/CTX_CREATED/CTX_MODIFIED/CTX_REMOVED/CTX_FETCHED/CTX_FETCHED_RO), expiration_time, immediate_commit, forced flag. Status transition matrix from Persistence.cxx. Destroyed after commit/rollback.",
           "None",
           "Correct — verified in Envelope.h / Persistence.cxx"),
    ("34", "Nokia template slide 22 (end frame)",
           "Nokia template slide 22 (1_Custom Layout) used as final slide with 'End frame' text as requested.",
           "None",
           "Correct"),
]


def main() -> None:
    doc = Document()

    doc.add_heading("Persistence Manager — Slide-by-Slide Change Summary", level=1)

    p = doc.add_paragraph()
    p.add_run("Deck: ").bold = True
    p.add_run(r"C:\ASRAWAT\WORK\CODE\CSCF\Persistence Manager.pptx")

    p = doc.add_paragraph()
    p.add_run("Reference code base: ").bold = True
    p.add_run("ims_common/pm")

    p = doc.add_paragraph()
    p.add_run("Nokia template: ").bold = True
    p.add_run(r"C:\ASRAWAT\WORK\CFX\2026PI2\Nokia 2026 - Basic PPT template_2.10.potx")

    p = doc.add_paragraph()
    p.add_run("Total slides in updated deck: ").bold = True
    p.add_run("34  (includes slide 24 as backup of old slide 23; slides 26-33 are expanded topic slides)")

    doc.add_paragraph()

    # --- Issues Summary section ---
    doc.add_heading("Issues / Gaps Found (needs follow-up)", level=2)
    issues = [(s, t, sm, iss, st) for (s, t, sm, iss, st) in rows if st != "Correct"]
    if issues:
        for slide, _, _, issue, status in issues:
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"Slide {slide} [{status}]: ").bold = True
            p.add_run(issue)
    else:
        doc.add_paragraph("No issues found.")

    doc.add_paragraph()

    # --- Full table ---
    doc.add_heading("Slide-by-Slide Detail", level=2)
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    headers = ["Slide", "Change Type", "Summary of Changes", "Issues / Gaps", "Status"]
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        for para in hdr_cells[i].paragraphs:
            for run in para.runs:
                run.bold = True

    for slide, change_type, summary, issue, status in rows:
        cells = table.add_row().cells
        cells[0].text = slide
        cells[1].text = change_type
        cells[2].text = summary
        cells[3].text = issue
        cells[4].text = status
        if status != "Correct":
            for para in cells[4].paragraphs:
                for run in para.runs:
                    run.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)

    doc.save(out_path)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
