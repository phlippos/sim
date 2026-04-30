import sys
import os

# Allow direct imports from WorldServer source (Agent, HolonomicKinematics, …)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'WorldServer'))
