"""Read and print full content of log files from CFXFM-10200 attachment."""
import os, zipfile

zip_path = r"C:\ASRAWAT\WORK\CODE\CSCF\.cursor\generated\attachments\CFXFM-10200\Avro_Cdr_3gpp_Bi_mTLS_Client_Auth_Failure_20260203_133741_P.zip"

TEXT_FILES = [
    "mcs02-cdr-kafka-proxy-778b565579-b48jl-cdr-kafka-proxy-ssclienttrace_RtpTrcErrors.log",
    "mcs02-cdr-kafka-proxy-778b565579-b48jl-cdr-kafka-proxy-ssclienttrace_trace.log",
    "mcs02-cdr-kafka-proxy-778b565579-b48jl-cdr-kafka-proxy-ssclienttrace_status1.log",
    "RtpDumpLog.log",
]

with zipfile.ZipFile(zip_path) as zf:
    for fname in TEXT_FILES:
        print(f"\n{'='*70}")
        print(f"FILE: {fname}")
        print(f"{'='*70}")
        with zf.open(fname) as fh:
            print(fh.read().decode("utf-8", errors="replace"))
