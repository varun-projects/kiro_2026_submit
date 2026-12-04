# EU / WHO Europe heat-health SOP passages

Paraphrased summaries written for this project from the sources in `../sources.json`. They are not quotations.
Check the original document before operational or clinical use.

Optional field: `pin: yes` keeps a safety-critical or policy-required passage in its section whenever its trigger holds.

Fields: `source` (ids in sources.json, comma separated), `section` (officials | residents | longterm),
`dept` (fire | medical | water | all), `when` (trigger: `&` = and, `|` = or; variables temp, nights, svi,
canopy, imperv, rank, delta, dept), `label`, `action` (template; {temp} {nights} {svi} {canopy} {imperv} {rank}
{delta} are filled from the hexagon), `guidance` (the SOP content used for retrieval), `keywords`.

## FIRE-HEATSTROKE-COOLING
source: ERC-2021-FA, EU-112
section: officials
dept: fire
when: temp>=35 | dept=climate
label: Fire/EMS dispatch
action: Pre-stage EMS units equipped for on-scene active cooling before the afternoon peak (peak {temp} °C, {nights} tropical nights/yr). For suspected heatstroke, crews start whole-body cold-water immersion where possible and keep cooling until core temperature is below 39 °C; otherwise any available active cooling.
guidance: Heatstroke is a medical emergency. European first-aid guidance recommends calling the emergency number and starting active cooling at once. Whole-body (neck-down) immersion in cold water is the preferred method and cooling continues until core temperature falls below about 39 °C. Where immersion is not possible, use any other active cooling such as cold-water spray, ice packs and fanning.
keywords: heatstroke ambulance ems cooling immersion emergency dispatch extreme heat

## FIRE-COOL-SPACES
source: WHO-EURO-2008-HHAP
section: officials
dept: fire
when: dept=climate | nights>=20
label: Emergency management
action: Keep the nearest public cool space open into the evening and publish its location with the heat-health warning ({nights} tropical nights/yr leave little night-time recovery).
guidance: Heat-health action plans rely on timely heat-health warnings linked to the national weather service and on reducing indoor heat exposure. Public cool spaces give people without a cool home somewhere to recover, and warm nights are a main driver of risk because the body cannot recover overnight.
keywords: cooling centre cool space warning night tropical nights emergency management alert

## MEDICAL-OUTREACH
source: WHO-EURO-2011
section: officials
dept: medical
when: svi>=65 | dept=svi
label: Health & social services
action: Start daily contact (phone or visit) with older people living alone, people with chronic illness and medical-baseline households (SVI {svi}%), and arrange transport to a cool space for anyone who cannot keep their home below 32 °C by day.
guidance: The heat response should give particular care to people at higher risk: older people, people who live alone or are isolated, people with chronic disease or on certain medicines, and infants. Health and social services should contact them regularly during a heatwave. Indoor temperature should ideally stay below 32 °C during the day and 24 °C at night.
keywords: vulnerable older elderly living alone wellness check social services outreach chronic illness

## MEDICAL-PRIMARY-CARE
source: WHO-EURO-2011
section: officials
dept: medical
when: svi>=50 | dept=svi
label: Primary care & pharmacies
action: Ask GPs and pharmacists to review patients on medicines that affect heat tolerance or hydration (for example diuretics) and to check that medicines are stored at the temperatures on their labels.
guidance: Advice for medical professionals: some medicines can impair the body's response to heat or affect fluid balance, so patients on them need review during hot weather. Medicines should be stored according to their label, usually below 25 °C or in a refrigerator.
keywords: medication review pharmacist gp primary care diuretics storage clinicians

## MEDICAL-ALERTS
source: WHO-EURO-2008-HHAP
section: officials
dept: medical
when: svi<65 & dept!=svi
label: Public alerts
action: Issue the heat-health warning in the main local languages and brief clinics, care homes and shelters on the same day.
guidance: A heat-related health information plan sends clear, timely messages to the public and to health and social care staff when a warning is issued, with extra effort to reach groups at higher risk.
keywords: communication warning languages sms alert clinics shelters information plan

## MEDICAL-CARE-HOMES
source: WHO-EURO-2011
section: officials
dept: medical
when: svi>=65
label: Care homes
action: Ask care homes in this area to check indoor temperatures several times a day, move residents to the coolest rooms and track their fluid intake.
guidance: Care homes and similar institutions should monitor indoor temperatures, keep at least one room cool, and make sure residents drink enough, because residents are among the people at highest risk.
keywords: care homes institutions residents indoor temperature monitoring hydration

## MEDICAL-SURVEILLANCE
source: WHO-EURO-2008-HHAP
section: officials
dept: medical
when: rank<=5
label: Surveillance
action: Track ambulance calls and daily deaths for this area during the alert, so the response can be adjusted within days (citywide rank #{rank}).
guidance: Real-time surveillance of health outcomes such as emergency calls and mortality during heat episodes is a core element of a heat-health action plan, together with evaluation after each season.
keywords: surveillance monitoring mortality ambulance calls evaluation

## WATER-SHADE-DRINKING
source: WHO-EURO-2021
section: officials
dept: water
when: canopy<20 | dept=morph
label: Public works operations
action: Set up temporary shade and free drinking-water points at exposed bus stops and squares ({imperv}% impervious cover, {canopy}% tree canopy).
guidance: Dense, sealed urban areas with little vegetation trap heat. During heat episodes, shade and access to drinking water in public spaces reduce exposure for people who have to be outside.
keywords: shade drinking water fountains bus stops public space heat island impervious

## WATER-SUPPLY
source: WHO-EURO-2021
section: officials
dept: water
when: dept=morph & imperv>=55
label: Water operations
action: Check pressure and availability of public fountains and hydrants in this area before the peak days, and keep public toilets and fountains open longer.
guidance: Heat raises water demand. Keeping drinking water available in public places is part of protecting people outdoors during heat episodes.
keywords: water supply fountains hydrants demand public works

## RES-PEAK-HOURS
source: WHO-EURO-2011
section: residents
dept: all
when: always
label: Peak heat hours
action: Avoid going out and avoid strenuous activity in the hottest part of the day. Spend time in a cool place; if your home is hot, use the nearest public cool space or library.
guidance: During a heatwave, stay out of the heat during the hottest hours, avoid strenuous physical activity, and spend some hours each day in a cool place.
keywords: hottest hours stay inside avoid activity cool place library

## RES-HOME-COOL
source: WHO-EURO-2011
section: residents
dept: all
when: always
label: Keep the home cool
action: Close shutters or curtains on sunny windows during the day and open windows at night when it is cooler outside. Aim for below 32 °C by day and 24 °C at night.
guidance: Keep living spaces cool: block sunlight during the day, ventilate at night when outside air is cooler, and check room temperature. Ideally indoor temperature stays below 32 °C during the day and 24 °C at night.
keywords: home shutters curtains ventilation night indoor temperature

## RES-FANS-HIGH-TEMP
source: WHO-EURO-2011
section: residents
dept: all
when: temp>=35
label: Fans in extreme heat
action: At {temp} °C a fan alone may not prevent heat illness. Cool your body with a shower or damp cloths, and move to a cooler place if you can.
guidance: Electric fans can give relief, but when the temperature is above about 35 °C they may not prevent heat-related illness. Cool showers, baths and damp cloths help lower body temperature.
keywords: fan electric fans extreme heat shower damp cloth cooling body

## RES-NIGHT-COOLING
source: WHO-EURO-2011
section: residents
dept: all
when: temp<35 & nights>=20
label: Night cooling
action: Nights stay warm here ({nights} tropical nights/yr): sleep in the coolest room, use a fan with damp cloths, and take a cool shower before bed.
guidance: Warm nights stop the body from recovering. Sleep in the coolest room, use fans where the temperature allows, and cool the body before sleeping.
keywords: night sleep tropical nights fan cool room

## RES-HYDRATION
source: WHO-EURO-2011
section: residents
dept: all
when: always
label: Drink and dress for heat
action: Drink water regularly, before you feel thirsty. Avoid alcohol and large amounts of caffeine and sugar. Wear light, loose clothing.
guidance: Drink regularly and avoid alcohol and too much caffeine and sugar. Wear light, loose-fitting clothes of natural materials.
keywords: hydration drink water thirst alcohol clothing

## RES-NEIGHBOURS
source: WHO-EURO-2011
section: residents
dept: all
when: svi>=60
label: Check on others
action: Check on older or isolated neighbours, family and friends at least once a day during the heatwave, and help them keep cool and drink.
guidance: Family, friends and neighbours who spend much of their time alone may need help on hot days. Check on them regularly during a heatwave.
keywords: neighbours older isolated alone check family friends

## RES-HEATSTROKE
source: ERC-2021-FA, WHO-EURO-2011, EU-112
section: residents
dept: all
when: always
pin: yes
label: If someone has heatstroke
action: Hot dry skin, confusion, fits or unconsciousness: call 112. Move the person somewhere cool and cool them at once with cold water, wet cloths and fanning. Do not give paracetamol or aspirin.
guidance: Signs of heatstroke include hot dry skin, confusion, convulsions and unconsciousness. Call the emergency number (112 across the EU). While waiting, move the person to a cool place, remove excess clothing and cool them actively, for example with cold water, cold packs at the neck, armpits and groin, and fanning. Do not give acetylsalicylic acid or paracetamol. Put an unconscious person on their side.
keywords: heatstroke 112 emergency first aid cooling symptoms confusion unconscious

## RES-ENERGY-SUPPORT
source: WHO-EURO-2021
section: residents
dept: all
when: svi>=60
label: Energy and cooling support
action: Ask the city or social services about national energy-poverty or social-tariff support, so cooling and refrigeration are not cut off during the heat.
guidance: Energy poverty limits people's ability to keep their homes cool and to store food and medicines safely. Social and energy measures are part of protecting low-income households from heat.
keywords: energy poverty bills tariff low income support cooling

## LT-EQUITY
source: WHO-EURO-2021, WHO-2026-HHAP
section: longterm
dept: all
when: svi>=65 | delta>=5
pin: yes
label: Equitable capital priority
action: Put this hexagon high on the list for EU and national climate-adaptation funding: its high social vulnerability (SVI {svi}%) raises long-term heat risk.
guidance: Heat risk is unequal: deprived neighbourhoods often combine more exposure with less capacity to cope. Heat-health action plans should target investment at the people and places at highest risk.
keywords: equity funding vulnerable neighbourhood investment priority adaptation

## LT-GREENING
source: WHO-EURO-2021
section: longterm
dept: water
when: canopy<22 | dept=morph
label: Urban greening
action: Raise street-tree canopy from {canopy}% toward 30% along residential streets and school routes.
guidance: Trees, parks and other green infrastructure reduce local temperatures and the urban heat island, and provide shade for people outdoors.
keywords: trees canopy greening parks green infrastructure shade heat island

## LT-SURFACES
source: WHO-EURO-2021
section: longterm
dept: water
when: imperv>=55
label: Cool and permeable surfaces
action: Use reflective roof coatings and permeable paving to replace part of the {imperv}% impervious cover.
guidance: Dark, sealed surfaces absorb heat. Reflective (cool) roofs and pavements and permeable surfaces reduce surface and air temperatures in dense districts.
keywords: cool roofs reflective surfaces permeable paving asphalt impervious

## LT-HOUSING
source: WHO-EURO-2021
section: longterm
dept: medical
when: svi>=50
label: Passive cooling in housing
action: Fund shading, insulation and night ventilation in social and older housing here, so homes can stay below 32 °C by day without relying on air conditioning.
guidance: Building design and retrofit (external shading, insulation, ventilation) reduce indoor heat exposure, which matters most for people who cannot afford or do not use air conditioning.
keywords: housing buildings insulation shading ventilation retrofit indoor heat

## LT-HHAP
source: WHO-2026-HHAP, WHO-EURO-2008-HHAP
section: longterm
dept: all
when: rank<=10
label: Heat-health action plan
action: Name this area in the city heat-health action plan, with a lead agency, warning triggers linked to the weather service, and an evaluation after each summer.
guidance: Core elements of a heat-health action plan: an agreed lead body and coordination, heat-health warnings linked to the weather service, a health information plan, reduced indoor heat exposure, care for vulnerable groups, prepared health and social care services, long-term urban planning, and real-time surveillance with evaluation.
keywords: heat-health action plan coordination lead agency warning evaluation planning

## LT-COOL-SPACES
source: WHO-EURO-2008-HHAP
section: longterm
dept: fire
when: always
label: Permanent cool spaces
action: Equip a community building in this area as a permanent public cool space with backup power.
guidance: Accessible cool spaces are a lasting part of reducing heat exposure for people without a cool home.
keywords: cool space community building resilience backup power refuge
