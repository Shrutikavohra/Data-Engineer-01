import subprocess
import os
import sys

DB = 'pipeline.db'
DATA_DIR = 'data'

def run(cmd):
    print("---- Running:", cmd)
    r = subprocess.run(cmd, shell=True)
    if r.returncode != 0:
        print("Command failed:", cmd)
        sys.exit(r.returncode)

def main():
    run(f'python ingest.py --db {DB} --data_dir {DATA_DIR}')

    run(f'python transform.py {DB}')

    run('python dq_checks.py')

    run('python queries.py')

if __name__ == '__main__':
    main()
