from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass
class SecurityState:
    stats: Dict[str, Any]
    objects: List[Dict[str, Any]]
    events: List[Dict[str, Any]]
    risks: List[Dict[str, Any]]
    alerts: List[Dict[str, Any]]
    decisions: List[Dict[str, Any]]
    officer: Dict[str, Any]
    timeline: List[Dict[str, Any]]
    snapshot_path: Optional[str] = None
    camera_id: Optional[str] = None
    camera_name: Optional[str] = None
