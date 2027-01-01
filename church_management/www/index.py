from church_management import public_events


def get_context(context):
	"""Home page. Rendered on each visit, so publishing or withdrawing a
	year of church events shows straight away."""
	context.no_cache = 1
	context.church_events = public_events.for_home_section()
