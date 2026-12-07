# Dataset manifest schema

Create one UTF-8 CSV or YAML manifest per approved data release. At minimum include: `dataset_id`, `description`, `source_url_or_archive_id`, `provider`, `licence`, `licence_verified_by`, `coverage`, `acquisition_date`, `original_filename`, `relative_path`, `sha256`, `size_bytes`, `preprocessing_command`, and `notes`.

Use `unknown` only where verification is pending; do not fabricate provenance, URLs, licences, checksums, or processing history. Manifests should describe externally retained data and must not embed the data itself.
