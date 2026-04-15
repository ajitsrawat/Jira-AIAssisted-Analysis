$ErrorActionPreference = "Stop"

$deckPath = "C:\ASRAWAT\WORK\CODE\CSCF\Persistence Manager.pptx"
$templatePath = "C:\ASRAWAT\WORK\CFX\2026PI2\Nokia 2026 - Basic PPT template_2.10.potx"
$generatedDir = "C:\ASRAWAT\WORK\CODE\CSCF\.cursor\generated"
$backupPath = Join-Path $generatedDir "Persistence Manager.backup.before_nokia_rebuild.pptx"
$tmpDeckPath = Join-Path $generatedDir "Persistence Manager.nokia_rebuilt.tmp.pptx"
$slide11Png = Join-Path $generatedDir "pm_slide11.png"
$slide12Png = Join-Path $generatedDir "pm_slide12.png"

New-Item -ItemType Directory -Force -Path $generatedDir | Out-Null
Copy-Item -Path $deckPath -Destination $backupPath -Force

function Release-ComObject($obj) {
    if ($null -ne $obj) {
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($obj) | Out-Null
    }
}

function Get-LayoutByName($presentation, $layoutName) {
    foreach ($layout in $presentation.SlideMaster.CustomLayouts) {
        if ($layout.Name -eq $layoutName) {
            return $layout
        }
    }
    throw "Layout not found: $layoutName"
}

function Set-BodyText($slide, $text, $codeMode) {
    $bodyShape = $null
    $maxArea = -1
    foreach ($shape in $slide.Shapes) {
        if ($shape.Type -eq 14 -and $shape.PlaceholderFormat.Type -eq 2) {
            $area = $shape.Width * $shape.Height
            if ($area -gt $maxArea) {
                $maxArea = $area
                $bodyShape = $shape
            }
        }
    }

    if ($null -eq $bodyShape) {
        throw "Body placeholder not found."
    }

    $bodyShape.TextFrame.TextRange.Text = $text
    if ($codeMode) {
        $bodyShape.TextFrame.TextRange.Font.Name = "Consolas"
        $bodyShape.TextFrame.TextRange.Font.Size = 14
        foreach ($para in $bodyShape.TextFrame.TextRange.Paragraphs()) {
            $para.ParagraphFormat.Bullet.Visible = 0
        }
    }
}

function Add-TitleBodySlide($presentation, $layoutName, $title, $body, $codeMode = $false) {
    $layout = Get-LayoutByName $presentation $layoutName
    $slide = $presentation.Slides.AddSlide($presentation.Slides.Count + 1, $layout)
    $slide.Shapes.Title.TextFrame.TextRange.Text = $title
    Set-BodyText -slide $slide -text $body -codeMode $codeMode
}

function Add-ImageSlide($presentation, $imagePath) {
    $layout = Get-LayoutByName $presentation "1.1 Blank"
    $slide = $presentation.Slides.AddSlide($presentation.Slides.Count + 1, $layout)
    $slide.Shapes.AddPicture(
        $imagePath,
        0,
        -1,
        0,
        0,
        $presentation.PageSetup.SlideWidth,
        $presentation.PageSetup.SlideHeight
    ) | Out-Null
}

$pp = $null
$src = $null
$tmpl = $null
$newPres = $null

try {
    $pp = New-Object -ComObject PowerPoint.Application

    # Export complex mapping diagrams from current deck (slides 11 and 12).
    $src = $pp.Presentations.Open($deckPath, $false, $true, $false)
    $src.Slides.Item(11).Export($slide11Png, "PNG")
    $src.Slides.Item(12).Export($slide12Png, "PNG")
    $src.Close()
    $src = $null

    # Build new deck from Nokia template.
    $tmpl = $pp.Presentations.Open($templatePath, $false, $true, $false)
    $tmpl.SaveAs($tmpDeckPath, 24) # ppSaveAsOpenXMLPresentation
    $tmpl.Close()
    $tmpl = $null

    $newPres = $pp.Presentations.Open($tmpDeckPath, $false, $false, $false)

    while ($newPres.Slides.Count -gt 0) {
        $newPres.Slides.Item(1).Delete()
    }

    Add-TitleBodySlide $newPres "1.2 Title" "Persistence Manager" "Aligned with current ims_common/pm implementation"

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "General purpose" @"
Provides context storage and lifecycle management
Provides context aggregation and convertible-context handling
Supports commit/rollback at SAPI transaction boundary
Supports dual-node mapping and context replication
Provides context cache and overflow/threshold protection
Integrates with State DB (datastore), including prefetch and delayed-write handling
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Storage media" @"
TSP context (persistent)
SDL/State DB context for non-RTP types (feature-flag based)
Main memory (volatile serialized)
File system simulation (module test only)
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Plug-in concept" @"
Persistence plug-in: TSP or SDL (selected at runtime for persistent scope)
Volatile serialized plug-in (memory)
Moduletest plug-in (file system simulation)
Convertible plug-in (memory + persistent backend)
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Commit concept" @"
PM first stores updates in a context buffer
After event handling, SAPI drives prepare_commit()/commit()
rollback() cancels pending buffered changes
Immediate-commit path exists for selected operations
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Context caching" @"
Stores a limited number of recently used contexts
Cache size is configurable
Cache lifetime is independent of transition cycle
Cache invalidation duration is configurable
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Avoiding TSP context overflow" @"
Create/update/emergency levels are applied during TSP operations
Volatile-serialized scope also tracks configured threshold usage
When configured levels are exceeded, PM raises warnings/exceptions
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Commit/Rollback mechanism" @"
SAPI is the privileged PM user for commit/rollback flow
Applications can read contexts directly but do not call global PM commit/rollback
Changes remain buffered until SAPI commit phase
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "TSP Cluster" @"
Master processes work with CTXs mastered locally on the CE
CTXs are replicated to peer CE for failover availability
Replication is carried via cluster interconnect
Higher layers use virtual CTX types; lower layer maps to real TSP/SDL context types per CE
Examples are shown on next slides
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Failover scenario for one process" @"
When the MASTER process goes down, BACKUP becomes PRIMARY receiver in backup alias group
Messages are routed by TSP to the BACKUP process
Messages are handled by BACKUP until MASTER recovery or role rebalance
"@

    Add-ImageSlide $newPres $slide11Png
    Add-ImageSlide $newPres $slide12Png

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "What gets lost" @"
All volatile data (pending transactions, compartments, security associations, etc.)
Not-yet-synchronized persistent context changes due to asynchronous replication timing
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Dialog context aggregation" @"
Aggregates dialog-related objects from different subsystems for one call
Reduces frequent storage access operations
Uses convertible contexts for optimized dialog handling
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Compression of contexts" @"
Serialized contexts can be compressed before write to storage
Compression plug-ins include deflate and lzma implementations
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Other parts of subsystem" @"
Danalyser - displays key INVITE/SUBSCRIBE dialog information
Ctxtool / CtxWriteTool - read/write raw contexts from command line
Reganalyser / lcrtool / memorytool - PM utility tooling
libserialization - standalone serialization support
libsersipmsg - SIP message serialization
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Implementation details" @"
Public headers: ims_common/inc_brq
Private headers: ims_common/pm/include
Implementation: ims_common/pm/src
Documentation: ims_common/pm/doc
Utilities: ims_common/pm/ctxtool, ims_common/pm/danalyser, ims_common/pm/reganalyser, ims_common/pm/lcrtool, ims_common/pm/memorytool
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Implementation details - cont." @"
libpm: main runtime library
libpm-sim: module-test library
libpm-rtp: PM with rtp-sim4pm context simulation
libAggrDlgCtx: dialog aggregation support
libcompression: compression support
libserialization: standalone serialization
libsersipmsg: SIP message serialization
libregdbwrapper: datastore wrapper support
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Module testing" @"
PM module tests are maintained in the CSCF moduletest tree
Typical coverage includes libpm-sim, libpm with rtp-sim4pm, aggregation, compression, and SIP message serialization
"@

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Initialization" @"
After create_sapi(), application registers required context types; PM collects them
create_sapi_end() finalizes registration and triggers PM initialization
PM initializes configured context types via IcmCtxInit2()/RtpCtxInit2()
Additional ICM/VNF/DB endpoint types may be included based on runtime configuration
"@

    Add-TitleBodySlide $newPres "1.3 Text" "PM usage example" @'
#include "CtxTypeMap.h"
#include "Persistence.h"
#include "PersistenceScopes.h"

using sapi::SerialId;
using sapi::PersistentObjectBaseImpl;

class MyCls :
  public PersistentObjectBaseImpl<MyCls, sapi::MYCLS_CTX_TYPE_ID>
{
public:
  virtual SerialId serial_id() const { return MYCLS_CTX_SERIAL_ID; }
  virtual ssize_t serialize(SerializeWriter& sw) const { return 0; }
  virtual ssize_t deserialize(DeserializeReader& dr) { return 0; }
};

register_serializable<MyCls>();
PersistenceScopes::register_ctx_type(MYCLS_CTX_TYPE_ID);
'@ $true

    Add-TitleBodySlide $newPres "1.3 Text" "PM usage example - cont." @'
PersistencePlugin* pPlugin =
  PersistenceScopes::create_persistence_plugin(MYCLS_CTX_TYPE_ID, "ctx_type_name");
MyCls::register_context_properties(pPlugin);

auto pMyClsCtx = pMyClsCtx->create_context("ctx_id");
pMyClsCtx = pMyClsCtx->update_context("ctx_id");
pMyClsCtx = pMyClsCtx->remove_context("ctx_id");
'@ $true

    Add-TitleBodySlide $newPres "1.4 Bulletpoint text 1 col" "Other items to mention" @"
Context mapping and configuration
Persistence plug-in behavior and selection
PersistentObject class hierarchy
Context names and error handling
Special PM users: SAPI, Overload
Dialog aggregation details
Upgradability and SAPI dependencies
Envelope lifecycle
"@

    $newPres.SaveAs($deckPath, 24)
    $newPres.Close()
    $newPres = $null
}
finally {
    if ($null -ne $newPres) { $newPres.Close() }
    if ($null -ne $tmpl) { $tmpl.Close() }
    if ($null -ne $src) { $src.Close() }
    if ($null -ne $pp) { $pp.Quit() }

    Release-ComObject $newPres
    Release-ComObject $tmpl
    Release-ComObject $src
    Release-ComObject $pp
}

Write-Output "Rebuilt deck using Nokia template."
