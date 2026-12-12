"""Service catalogue and local, synthetic service desk examples."""
SERVICES=(
 {"id":"voice","name":"VAYRAI Voice","headline":"Answer more calls","description":"A receptionist-style experience for common questions, enquiry capture and booking requests.","features":["Voice receptionist","FAQ responses","Escalation to your team"],"status":"Browser speech demo; telephony not connected"},
 {"id":"booking","name":"VAYRAI Booking","headline":"Make appointments easier","description":"Guide customers to available times, reduce administrative work and prepare calendar events.","features":["Appointment selection","Calendar event download","Reminder workflow design"],"status":"Local booking demo; calendar sync pending"},
 {"id":"sales","name":"VAYRAI Sales","headline":"Turn enquiries into opportunities","description":"Capture enquiries, qualify interest and maintain a clear customer pipeline.","features":["Lead capture","Qualification","Pipeline tracking"],"status":"Opt-in private CRM enquiry capture; verified paid account required"},
 {"id":"reputation","name":"VAYRAI Reputation","headline":"Make customer feedback easy","description":"Prepare neutral review invitations for all eligible customers, not just happy ones.","features":["Review invitation drafts","Feedback tracking design","No review gating"],"status":"Review-response drafts; live review monitoring and sending not connected"},
 {"id":"engage","name":"VAYRAI Engage","headline":"Follow up without losing the human touch","description":"Plan timely follow-ups, stop when a customer responds and honor unsubscribe requests.","features":["Email draft sequence","Consent checks","Stop conditions"],"status":"Local drafts; email and WhatsApp connections pending"},
 {"id":"assistant","name":"VAYRAI Assistant","headline":"Respond to everyday questions","description":"Give customers clear answers using approved business information and hand off uncertain requests.","features":["FAQ chat","Booking guidance","Human handoff"],"status":"Local scripted chat demo; live model activation pending"},
 {"id":"studio","name":"VAYRAI Studio","headline":"Build a better digital presence","description":"Design campaign graphics and static website drafts, with creative and business planning tools.","features":["Website draft builder","Social graphics","Campaign scripts"],"status":"Local branded website, image, short-video and report exports available in OMNI 2.0"},
)
INDUSTRIES={
 "clinic":("Clinics & dental practices","Appointment enquiries and opening hours; never diagnose or collect clinical information in the demo."),
 "salon":("Salons & wellness","Service enquiries, appointment requests and polite reminders."),
 "trades":("Home & trade services","Job enquiries, estimates and call-back scheduling."),
 "property":("Property & professional services","Consultation requests, qualification and follow-ups."),
 "auto":("Automotive services","Service booking requests and status enquiries."),
 "retail":("Retail & e-commerce","Product enquiries, customer service and post-service feedback."),
}
def catalogue():return SERVICES
