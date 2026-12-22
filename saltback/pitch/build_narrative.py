"""Writes narrative.docx in the contest's format: 12 pt, double-spaced, 1-inch margins, no cover page.
Text in [brackets] is for the team to fill in and is highlighted yellow. Run: python build_narrative.py"""
import re
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_COLOR_INDEX

TITLE = 'Saltback: Salt the Road, Not the River'
TEXT = [
('The problem', [
"Every winter, road crews have to guess. They know how much snow fell, and they know how much salt their trucks spread. Nobody tells them how much salt the road needed. If a crew uses too little, drivers slide and the phone rings. If a crew uses too much, nothing seems to happen, because the extra salt washes down the storm drain. So crews play it safe and guess high.",
"That guess has become expensive. In October 2026, water flooded the Morton salt mine in Fairport, Ohio, and mining stopped. The city of Ashtabula had paid $57 a ton, and it paid $148 for an emergency order. Near Pittsburgh, a group of about 100 communities asked four large suppliers for a price. One replied, and the price rose from $88 to $152 a ton.",
"The water pays too. According to the Minnesota Pollution Control Agency, one teaspoon of salt permanently pollutes five gallons of water. The U.S. Geological Survey found that salt levels were rising in 84 percent of the urban streams it studied."]),
('Who has this problem', [
"Our customer is the person who runs public works in a small snow-belt town. This person buys the salt, answers for safe roads, and has no way to check whether last night’s rate was right. The United States has more than 35,000 cities and townships, and many of the northern ones salt their own roads. State and local agencies spend more than $2.3 billion a year on snow and ice control. People who drink from local wells and care about local streams benefit as well.",
"[Add what you learned from interviews: how many public works staff you talked to, one short quote you have permission to use, and one thing that surprised you.]"]),
('Our solution', [
"Saltback measures the salt that washes off the road and tells the crew how much to spread next time. It works in three steps. First, a small sensor hangs in a storm drain. Salty water conducts electricity better than fresh water, so the sensor can read how much salt is in the runoff. Second, our software combines those readings with the weather and the truck log, and works out how much salt the road needed. Third, the town gets a short report with one number for the next storm.",
"For example, in one simulated storm the crew spread 200 pounds per lane-mile, and 80 pounds would have kept the road just as clear. Saltback does not tell the crew to drop to 80. It says to try 150. We never lower a rate by more than 25 percent at a time, and we raise the rate when a road needed more salt. The crew always makes the final decision."]),
('Why it is different', [
"Towns have other choices, but each one stops short of the answer. A lab-grade salt logger costs about $1,000 and gives only raw data. A roadside weather station costs thousands of dollars and never sees the salt. Training works well. Minnesota reports that many groups that took its Smart Salting course cut their salt use by 30 to 70 percent. But a class teaches general rules, and it cannot tell a crew how last night went on Route 4. We did not find a product that turns drain readings into a salt rate for the crew. Saltback does that, and each storm teaches it more about each road."]),
('How the business works', [
"We plan to charge a town $2,400 a year for three sensors, a report after every storm, and a rate card for the crew. The parts for one sensor cost about $112, so the parts for a town cost about $336, once. Shipping, repairs and our time come on top of that.",
"The salt a town saves should cover the price. Take a town that uses 700 tons of salt a winter. We start with a cautious plan that uses 6 percent less salt. At $88 a ton, that saves about $3,700 in the first winter. At $152 a ton, it saves about $6,400. Our full plan, at 13 percent less, would save about $8,000 to $13,800. These rates come from our simulations, and our price still needs testing with real towns.",
"We will begin with three free pilots, in exchange for data and feedback. Next we will reach their neighbors, because towns already join together to buy salt. Twenty-five towns would bring in $60,000 a year. Our long-term goal of 250 towns would bring in $600,000 a year, from less than 1 percent of the country’s cities and townships."]),
('What we have done so far', [
"We built a working simulator that anyone can try at saltback.netlify.app. In one simulated winter of 12 storms, a typical crew used 71 tons of salt, and the road was icy for 15.6 hours. With Saltback, the crew used 62 tons, and the road was icy for 5.6 hours. We then ran 200 more winters and changed the physics at random. Saltback saved 9 to 14 percent of the salt, and no winter was icier overall. In about one in ten of those winters, at least one storm was noticeably icier, so we start with small changes.",
"We have also finished the full design of the sensor, with 3D models, drawings, a parts list, a build guide and the device code. We want to be clear about what is not proven. A simulation is not a road, and the device code has not run on a real board yet. [Update this if you have built or tested a sensor. Say what you tested and what you found.]",
"In January we will build the first sensor and test it in buckets of water with known amounts of salt. In February and March we want to hang one in a real drain, with a town’s permission. Next winter we plan to run three pilot towns."]),
('Our team', [
"[Name] leads the pitch and talks with towns. [One sentence on a skill or experience that fits.] [Name] leads the sensor build. [One sentence.] [Name] leads software and data. [One sentence.] Our advisor, [name], is [job, and how they help]. We are looking for one more person on our side: a public works director who will lend us one storm drain. [Say why this problem matters to your team.]"]),
]

d = Document()
s = d.sections[0]
s.page_width, s.page_height = Inches(8.5), Inches(11)
for m in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'): setattr(s, m, Inches(1))
st = d.styles['Normal']; st.font.name = 'Times New Roman'; st.font.size = Pt(12)
st.paragraph_format.line_spacing = 2.0; st.paragraph_format.space_after = Pt(0); st.paragraph_format.space_before = Pt(0)
d.core_properties.title = TITLE; d.core_properties.author = ''

def para(text, bold=False, indent=False, keep=False):
    p = d.add_paragraph(); p.paragraph_format.keep_with_next = keep
    if indent: p.paragraph_format.first_line_indent = Inches(0.5)
    for part in re.split(r'(\[[^\]]*\])', text):
        if part:
            r = p.add_run(part); r.bold = bold
            if part[0] == '[': r.font.highlight_color = WD_COLOR_INDEX.YELLOW
para(TITLE, bold=True, keep=True)
for h, ps in TEXT:
    para(h, bold=True, keep=True)
    for t in ps: para(t, indent=True)
d.save('narrative.docx')
print(sum(len(t.split()) for _, ps in TEXT for t in ps), 'words')
