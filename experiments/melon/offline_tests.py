"""Run the research unittest suite with outbound sockets blocked."""

import socket
import unittest
from unittest.mock import patch

from experiments.melon.audit import ROOT


def main() -> None:
    with patch.object(socket.socket, "connect", side_effect=AssertionError("Network prohibited in offline tests")), \
         patch.object(socket, "create_connection", side_effect=AssertionError("Network prohibited in offline tests")):
        suite = unittest.defaultTestLoader.discover(str(ROOT / "experiments/melon"), pattern="test_*.py", top_level_dir=str(ROOT))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
