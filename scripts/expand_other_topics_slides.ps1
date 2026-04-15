$ErrorActionPreference = "Stop"
$deck = 'C:\ASRAWAT\WORK\CODE\CSCF\Persistence Manager.pptx'
$pp   = $null
$pres = $null

function Release-Com($o) { if($null -ne $o){ [System.Runtime.Interopservices.Marshal]::ReleaseComObject($o) | Out-Null } }

function Get-Layout($pres, $name) {
    foreach ($l in $pres.SlideMaster.CustomLayouts) { if ($l.Name -eq $name) { return $l } }
    throw "Layout not found: $name"
}

function Add-Slide($pres, $afterIndex, $layoutName, $title, $bullets) {
    $layout = Get-Layout $pres $layoutName
    $slide  = $pres.Slides.AddSlide($afterIndex + 1, $layout)
    $slide.Shapes.Item(1).TextFrame.TextRange.Text = $title

    # find largest body placeholder
    $body = $null; $maxA = -1
    foreach ($sh in $slide.Shapes) {
        if ($sh.HasTextFrame -and $sh.Type -eq 14 -and $sh.PlaceholderFormat.Type -eq 2) {
            $a = $sh.Width * $sh.Height
            if ($a -gt $maxA) { $maxA = $a; $body = $sh }
        }
    }
    if ($null -ne $body) {
        $body.TextFrame.TextRange.Text = $bullets
    }
    return $slide
}

try {
    $pp   = New-Object -ComObject PowerPoint.Application
    $pres = $pp.Presentations.Open($deck, $false, $false, $false)

    # Find "Other items to mention" slide (should be slide 25)
    $overviewIdx = -1
    for ($i = 1; $i -le $pres.Slides.Count; $i++) {
        foreach ($sh in $pres.Slides.Item($i).Shapes) {
            if ($sh.HasTextFrame -and $sh.TextFrame.TextRange.Text -like "*Other items to mention*") {
                $overviewIdx = $i; break
            }
        }
        if ($overviewIdx -gt 0) { break }
    }
    if ($overviewIdx -lt 0) { throw "Could not find 'Other items to mention' slide" }
    Write-Output "Found overview slide at index: $overviewIdx"

    # Rewrite overview slide as a proper agenda
    $overview = $pres.Slides.Item($overviewIdx)
    $overview.Shapes.Item(1).TextFrame.TextRange.Text = "Additional Topics"
    $overviewBody = $null; $maxA = -1
    foreach ($sh in $overview.Shapes) {
        if ($sh.HasTextFrame -and $sh.Type -eq 14 -and $sh.PlaceholderFormat.Type -eq 2) {
            $a = $sh.Width * $sh.Height
            if ($a -gt $maxA) { $maxA = $a; $overviewBody = $sh }
        }
    }
    if ($null -ne $overviewBody) {
        $overviewBody.TextFrame.TextRange.Text = @"
Context mapping and configuration
Persistence plug-in selection logic
PersistentObject class hierarchy
Context names and error handling
Special PM users: SAPI and Overload
Dialog aggregation internals
Upgradability via SerialId
Envelope lifecycle
"@
    }

    # Insert 8 topic slides after the overview
    $ins = $overviewIdx

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Context mapping and configuration" @"
CtxTypeMap: runtime-loaded table mapping internal context IDs to TSP context types
Per-entry columns: INTERNALID, TSPIDCE1, PERSISTENCESCOPE, ISBACKUPED, ACCESSBOTHTYPE, LIFETIME, CACHEDENTRIES, RESERVECREATE, RESERVEUPDATE, RESERVEEMERGENCY, RESERVEHYSTERESIS, COLLATION_ID
Loaded at startup; queried via PersistenceScopes::is_ctx_type_configured()
Key PMConfig parameters: datastore host/port, cache invalidation duration, delayed write duration, volatile threshold factor, connection timeout/heartbeat
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Persistence plug-in selection logic" @"
PM_STORAGE_PERSISTENT: TSP plugin by default; SDL plugin if IcmIsPrefetchEnabled AND IcmIsDispatcherSeperated AND is_ctx_non_rtp (all runtime feature flags)
PM_STORAGE_VOLATILE / PM_STORAGE_VOL_SERIALIZED: PersistencePluginVolatileSerialized (in-memory)
PM_STORAGE_CONVERTIBLE: PersistencePluginConvertible — wraps both volatile and persistent backends; used for dialog aggregation
MODULETEST_SUPPORT build: PersistencePluginModuleTest (file system simulation)
Selection performed in PersistenceScopes::create_persistence_plugin()
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "PersistentObject class hierarchy" @"
PersistentObject: base class — holds Envelope, provides create/update/remove/read_context API
PersistentObjectBaseImpl<T, ctx_type_id>: CRTP template — provides typed static methods; users derive from this
User must implement: serial_id(), serialize(SerializeWriter&), deserialize(DeserializeReader&)
register_serializable<T>(): registers class for dynamic deserialization by serial_id lookup
register_context_properties(PersistencePlugin*): wires context type to PM's internal type table
PersistencePlugin: abstract base for all storage backends (TSP, SDL, volatile, moduletest, convertible)
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Context names and error handling" @"
Context name derived from ctx_id via configurable CtxIdMapping function
Max TSP context name length = 21 bytes (22 with PPI/VNF-ID prefix via IcmIsVnfIdPrefixEnabled)
Name length validated at plugin creation; assertion raised if TSP max_name_len is too small
Error types:
  ExResourceExhaustion (base::BaseException) — context space overflow; catch and handle gracefully
  ExPMFailure (sapi) — general PM failure
  base::BaseException — lower-level assertion or internal failure
  PM_THROW / PM_EX / PM_FAILURE macros used internally for structured error raising
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Special PM users: SAPI and Overload" @"
SAPI:
  Sole caller of prepare_commit() / commit() / rollback()
  Drives context type registration via create_sapi() / create_sapi_end()
  Starts delayed-write timer when prefetch is enabled
  Receives NEM config-update signal and triggers PM reconfiguration
Overload:
  Queries context occupancy via CtxThresholdShm (shared memory threshold interface)
  Uses context counts to assess system load and trigger overload control
  Threshold values per context type are configured via CtxTypeMap (RESERVECREATE / RESERVEUPDATE / RESERVEEMERGENCY / RESERVEHYSTERESIS)
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Dialog aggregation internals" @"
Purpose: batch context writes for all dialog-related objects of one call into a single TSP operation
Key classes: Aggregate, AggregatedPartition, AggregateRebirthHandler
Storage scope: PM_SCOPE_DIALOG_AGGREGATE (PM_STORAGE_CONVERTIBLE)
Context type: PM_CTX_TYPE_RCOM_DIALOG_AGGR
Behaviour:
  Objects start as volatile; promoted to persistent (TSP/SDL) on first commit
  AggregatedPartition manages individual subsystem partitions within one aggregate
  AggregateRebirthHandler restores aggregated contexts after process rebirth
Library: libAggrDlgCtx (libAggrDlgCtx.gmk)
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Upgradability via SerialId" @"
Each PersistentObject subclass returns a unique SerialId from serial_id()
SerialId is written as a header in the serialized buffer (network byte order)
On deserialization, PM calls dynamic_deserialize() which reads the SerialId and dispatches to the correct class via register_serializable<T>() registry
Enables safe rolling upgrades: old and new versions of a context class can coexist during transition
If SerialId is not recognized, deserialization fails gracefully rather than crashing
Developers must: increment SerialId when serialized data format changes; maintain backward-compatible deserialize() if needed
"@ | Out-Null

    $ins++
    Add-Slide $pres ($ins-1) "1.4 Bulletpoint text 1 col" "Envelope lifecycle" @"
Created: when context enters the PM buffer via create/update/remove_context call
Tracks per-context metadata:
  ctx_type, ctx_id, node_id (mCE1 / mCE2 / AUTO), emergency_call flag
  status: NO_CONTEXT, CTX_CREATED, CTX_MODIFIED, CTX_REMOVED, CTX_FETCHED, CTX_FETCHED_RO
  expiration_time, serialized_ctx (offset + size into shared buffer)
  immediate_commit flag (SDL path: flush immediately, not at transaction end)
  forced flag (remove survives rollback if set)
Status transition rules (verified in Persistence.cxx):
  CREATED + modify = CREATED | CREATED + remove = NO_CONTEXT
  MODIFIED + remove = REMOVED | REMOVED + create = CREATED
Destroyed: after commit() flushes to storage or rollback() discards the buffer
"@ | Out-Null

    $pres.Save()
    Write-Output ("Deck saved. Total slides: " + $pres.Slides.Count)
    $pres.Close(); $pres = $null
}
finally {
    if ($null -ne $pres) { try { $pres.Close() } catch {} }
    if ($null -ne $pp)   { $pp.Quit() }
    Release-Com $pres
    Release-Com $pp
}
