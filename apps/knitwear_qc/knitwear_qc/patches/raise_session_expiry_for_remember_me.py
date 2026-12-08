from knitwear_qc.install import ensure_remember_me_session_expiry


def execute():
	"""One-time raise of System Settings.session_expiry for Remember Me sessions."""
	ensure_remember_me_session_expiry()
