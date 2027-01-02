# Copyright (c) 2027, Jeomar Bayoguina and contributors
# For license information, please see license.txt
from frappe.model.document import Document


class EnvelopeAssignment(Document):
	"""One line of the approved envelope numbering: who gets which number.
	The public "Find your envelope number" page reads this list."""
