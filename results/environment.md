# Benchmark Environment

## Host and Runtime
- Host OS: Windows with WSL2
- Linux Distribution: Ubuntu 24.04 LTS
- WSL Distribution: DBResearch
- Docker Engine: 29.10.1
- Docker Compose: 5.8.1
- CPU threads visible to WSL: 12
- RAM visible to WSL: 6.7 GiB
- Available RAM at inspection: 5.7 GiB
- Swap: 2 GiB

## Database Versions
- PostgreSQL: 19.0 (Debian 19.0-2.pgdg12+1)
- MongoDB: 8.0.18
- MongoDB Storage Engine: WiredTiger

## PostgreSQL Baseline Configuration
- synchronous_commit: on
- shared_buffers: 128MB
- work_mem: 4MB
- effective_cache_size: 4GB
- max_connections: 100
- wal_level: replica
- fsync: on
- full_page_writes: on
- checkpoint_timeout: 5min
- max_wal_size: 1GB

## MongoDB Baseline Observations
- Storage Engine: WiredTiger
- Maximum configured WiredTiger cache: approximately 2.85 GiB
- Journal log maximum file size: 100 MiB
- Current connections during inspection: 4
- Write Concern for benchmark: to be explicitly configured as { w: 1, j: true }

## Experimental Notes
- Databases are run sequentially, not concurrently.
- PostgreSQL and MongoDB use separate persistent Docker volumes.
- No benchmark measurements have been collected yet.
- Hardware and runtime settings must be recorded again before final experiments.
- MongoDB default read/write concern has not been verified through getDefaultRWConcern because the server is running as a standalone node.

## Python Environment
- Python: Python 3.12.3
- Virtual environment: .venv

## Python Packages
contourpy==1.4.0
cycler==0.12.1
dnspython==2.9.2
fonttools==4.69.1
kiwisolver==1.5.1
matplotlib==3.11.2
numpy==2.5.5
packaging==26.4
pandas==3.1.2
pillow==13.0.0
psutil==7.2.2
psycopg==3.3.9
psycopg-binary==3.3.9
pymongo==4.20.2
pyparsing==3.3.3
python-dateutil==4.0.0
typing_extensions==4.16.0
tzdata==2026.6
