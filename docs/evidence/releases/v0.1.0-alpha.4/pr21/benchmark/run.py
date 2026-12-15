"""Run the complete SSD benchmark using only locally installed models."""
import argparse
from pathlib import Path
import tempfile
import benchmark
import report
import stage

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='New results directory on the test volume')
    parser.add_argument('--kit',type=Path,default=Path('/Volumes/OFFLINE-KIT/offline-kit/models/ollama'))
    parser.add_argument('--host',type=Path,default=Path.home()/'.ollama/models')
    args=parser.parse_args()
    output=args.output.absolute()
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        parser.error('Choose a new folder under an existing directory')
    with tempfile.TemporaryDirectory(prefix='.model-trial-',dir=output.parent) as tmp:
        store=Path(tmp).resolve()/'models'
        stage.stage(store,args.kit.absolute(),args.host.absolute())
        benchmark.main(store,output)
    report.report(output)
    print(output/'comparison.html')

if __name__=='__main__':
    main()
