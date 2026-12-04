# Downloads the published EU / WHO Europe heat guidance used to write rag/corpus/*.md.
# The PDFs are for local reading only (licences: CC BY-NC-SA 3.0 IGO for WHO; journal licence for ERC).
# They are git-ignored and are NOT redistributed. Run: powershell -File rag\fetch_sources.ps1 (from local_app)
$ErrorActionPreference = "Continue"
$d = Join-Path $PSScriptRoot "sources_raw"
New-Item -ItemType Directory -Force $d | Out-Null
$docs = [ordered]@{
  "who_euro_2011_public_health_advice.pdf"  = "https://iris.who.int/server/api/core/bitstreams/2afe4d30-4655-4c83-be06-2d570b31be6d/content"
  "erc_2021_first_aid.pdf"                  = "https://www.cebap.org/storage/cebap/zideman-2021-erc-guidelines-2021-first-aid.pdf"
  "who_2026_hhap_exec_summary.pdf"          = "https://www.who.int/docs/librariesprovider2/default-document-library/who-hhap-guidance-exec-summary-eng-2026.pdf?download=true&sfvrsn=bee14f79_7"
  "who_2026_heat_infosheet.pdf"             = "https://www.who.int/docs/librariesprovider2/default-document-library/who-heat-infosheet-eng-2026.pdf?download=true&sfvrsn=43f51dad_28"
  "who_euro_2021_heat_health_evidence.pdf"  = "https://iris.who.int/server/api/core/bitstreams/7193ff44-7a24-46b3-a3bd-b0edfd40e81c/content"
  "who_euro_2008_hhap_guidance.pdf"         = "https://heathealth.info/wp-content/uploads/E91347.pdf"
}
foreach ($k in $docs.Keys) {
  try {
    $out = Join-Path $d $k
    Invoke-WebRequest -Uri $docs[$k] -OutFile $out -UseBasicParsing -TimeoutSec 120
    $head = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($out), 0, 5)
    if ($head -ne "%PDF-") { Remove-Item $out; throw "not a PDF (the site returned a web page)" }
    "{0}: {1:N0} KB" -f $k, ((Get-Item $out).Length / 1KB)
  } catch {
    "{0}: FAILED {1}" -f $k, $_.Exception.Message
  }
}
