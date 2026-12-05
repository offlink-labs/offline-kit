#!/usr/bin/env python3
"""Serve only the prepared bundle's disposable data root on loopback."""
from pathlib import Path
import sys
import uvicorn
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import offline_kit.map_packages as packages
original=packages.register_region_packages

def register(app, root, **kwargs):
    return original(app,root,catalog_path=ROOT/'candidate-catalog.json',**kwargs)

packages.register_region_packages=register
from offline_kit.web import create_app
app=create_app(root=ROOT/'test-data',static_dir=ROOT/'frontend/dist')
if __name__=='__main__':
    uvicorn.run(app,host='127.0.0.1',port=8778,log_level='warning')
