# Indoor scenes: where to look for each kind of place

Read the section for your scene. The workflow is in `indoor.md`. Adapted from indoor-geolocator (MIT, see `licenses/indoor-geolocator.txt`).

Record the scene first: `board.py clue "Scene: hotel room" --kind scene --status observed`.
Each section gives the routes in order, the usual mistakes, and the level you can expect to reach. Several sections can apply at once.
As soon as you have a region, also run a picture search for this kind of place there (`indoor.md` section 3).
"Search by image" below means a Bing image search, and only after the user agrees to an upload.

## Hotel room, lobby, corridor

**Recognise:** key-card power slot, luggage rack, minibar or kettle tray, a folded towel, a "Do not disturb"
hanger, a safe, slippers, an evacuation plan on the back of the door, branded toiletries or stationery, a TV
welcome screen, a room-service folder, or numbered doors along a corridor.

**Fastest routes:**
0. **Search by image**, if the user agrees: the full photo, then tight crops (headboard art, carpet, lamp, the
   view). Booking sites hold many photos of hotel rooms. The same photo on the hotel's own page is a strong lead;
   the same photo on the pages of several branches is the brand's stock picture. Most similar images are
   other hotels that look the same, so compare before you trust a title.
1. **Name text**: stationery, pens, notepads, key-card sleeves, toiletries, laundry bags, coasters,
   bathrobes, the TV welcome page or the Wi-Fi card (SSID). Read it on a crop, then
   `poi.py "<name>" --city <city> --out v.json` and `board.py add --from v.json --level point`.
2. **Evacuation plan** (back of the door): it often prints the hotel name, the street, the floor and room
   number, and the floor shape, which you can compare with the building footprint in OSM.
3. **Brand identification** from the design package: headboard, carpet, lamp, desk, art, bathroom
   fittings. Brands reuse identical rooms across hundreds of properties, so treat a brand as a
   *category*, then:
4. **Enumerate every property** of the brand in the candidate area:
   `osm.py find --bbox <s,w,n,e> '["tourism"="hotel"]["brand"~"<brand>"]' --out v.json`.
   OSM `brand` tags are incomplete, so also try `["name"~"<brand>"]` and the brand's own hotel directory.
5. **Separate the properties** with room-specific invariants: the window view (skyline, the building
   opposite, the floor height), the window type, the ceiling height, the room shape (corner or
   standard), and local art (many chains commission local artwork for each property; a painting of a
   local landmark also gives the town). Then the photos: `refs.py "<property> <room type>"`
   for every property on the board; agreement on the window, ceiling or view separates properties,
   agreement on furniture only does not.
6. **Reference photos**: the official website gallery, Booking.com, Expedia/Hotels.com, Agoda,
   Tripadvisor traveller photos (dated, unedited, often show the view), Google Maps photos and indoor
   Street View, and regional platforms (last section). Traveller photos are independent of the
   hotel's marketing.

**Traps:** rooms on opposite sides of a corridor are often **mirror images**, so compare a
flipped copy too (`imgprep.py variants`, then `match.py rank --query <flip>`). Independent hotels of one
region and era look alike (panelled lounges, patterned carpets): resemblance is the category.
Sister hotels of one owner share furniture, carpets and art: when two of them "match", the match
belongs to the group and its area, and only a fixed feature or the view names the hotel
(`indoor.md` section 4). Renovations replace carpets and furniture, so compare invariants and
check photo dates. Toiletries and amenity brands (and sometimes the room design) are shared across
unrelated hotels. "Hotel art" can be mass-produced prints.

**Reachable:** site, often with high confidence (the name plus matched photos). Room level only with a room number or a
view match plus floor geometry.

## Rental, home, real estate

**Recognise:** lived-in clutter, personal décor, a kitchen in the shot, listing-style wide-angle framing,
staged furniture, a "for rent" or agency watermark.

**Privacy (SKILL.md hard rule 0):** a private home is a person's home. If it looks like a private residence
and the user stated no purpose, ask once what it is for. Without a legitimate purpose, stop at city or
neighbourhood. Listings (short-term rentals, real estate) are commercial adverts, so matching one is
fine. Still redact host and owner names and never publish the flat number of a private home.

**Fastest routes:**
1. **Listing match**: wide-angle, bright, staged photos with a watermark suggest a listing. Search by
   image if the user agrees, then search the right platform for the country: Airbnb, Vrbo or Booking.com for short
   stays, and the real-estate portals per country (last section). A listing with the same photo is
   the source: its page gives the street or the building.
2. **Country and city** from the standards (indoor-clues.md sections 5–10), which is the main tool here. Then
   the window view.
3. **Building type**: a Soviet-era panel block, a Haussmann apartment, a Japanese mansion or apāto, a
   Korean apartment complex, an HDB flat in Singapore, a Hong Kong public housing estate, a US suburban
   tract house. This narrows the district, and the window view pins it.
4. **Mail, parcels, school notices, local business calendars and fridge magnets**: these give the city or
   postcode (redact names and the house number of a private address).

**Reference photos:** the listing's own gallery (more rooms, the exterior and the view), the same flat
re-listed over the years (sale and rent), Street View of the exterior if the listing gives the street.

**Reachable:** a listing gives the site, but report it only at the precision the purpose justifies.
Otherwise city or district.

## Restaurant, café, bar

**Recognise:** tables in rows, menus, a counter or bar, taps, a coffee machine, a pass to the kitchen,
table numbers.

**Fastest routes:**
1. **Name**: menu header, receipt, napkins, cups, sugar sachets, coasters, staff aprons, Wi-Fi card,
   window lettering seen from inside (read it on a mirrored copy).
2. **Displayed licences and certificates** (often the address itself):
   - UK: Food Hygiene Rating sticker (FSA, 0–5); Scotland's FHIS pass sticker.
   - US: NYC letter grade (A/B/C) and other city grade cards; Toronto DineSafe.
   - Nordics: Denmark's Smiley (Fødevarestyrelsen) report and Norway's Smilefjes, both with the
     business name.
   - China: 营业执照 (business licence: name, address, credit code) and 食品经营许可证 (food business
     licence), with the hygiene face rating.
   - Korea: 영업신고증 (registration: trade name, address).
   - Japan: 営業許可証 (business permit).
   - Taiwan: a restaurant hygiene-grade certificate.
3. **Menu analysis**: dish names, spelling, prices and currency, the service-charge or tax line, opening
   hours, phone or URL. Search exact dish strings in quotes with the currency.
4. **Review platforms**, which have huge photo sets of interiors: Google Maps, Tripadvisor, Yelp
   (US/CA/some EU), Tabelog / Retty / Gurunavi (JP), Naver Map / Kakao Map
   (KR), OpenRice (HK, also MY/SG/TH/ID/PH), Zomato (IN, AE…), Wongnai (TH), TheFork (FR/ES/IT/…),
   Foursquare. For bars, Untappd lists the beers on tap.
5. **Chain → branch**: enumerate the branches
   (`osm.py find --bbox <s,w,n,e> '["brand"~"<chain>"]'`), then separate them with the local
   layout, the view, murals and neighbourhood art (`refs.py "<chain> <branch or street>"`).
6. **Describe the unusual thing**: a sculpture, a themed ceiling, a mural, an aquarium, a famous
   chandelier. `refs.py "<kind of venue> <the thing> <region>"` and the same words in your web
   search usually find a one-of-a-kind interior faster than anything else.

**Traps:** chains clone interiors; restaurants change names and owners but keep the room. Menus,
cups and pens travel. Check the photo date against the venue's opening (and closing) date.

**Reachable:** site, frequently with high confidence.

## Retail, mall, supermarket

**Recognise:** shelving, price tags, checkouts, a mall atrium, escalators, storefronts across a void.

**Fastest routes:**
1. **Retailer** from logos, shelf-edge label design, own-brand products, loyalty-scheme signs, bag
   colours and uniforms. Prices, currency and tax wording give the country (indoor-clues.md sections 3 and 11).
2. **Mall directory** ("You are here", 現在地, 您在此处, 현재 위치): the mall name, the floor naming
   (LG/UG/B1/M), store neighbours and the shape of the floor plan. Neighbouring store names visible
   across the atrium form a unique **co-location set**. Query it in OSM: shops tagged with `level` in
   a `shop=mall`, or `osm.py near`.
3. **Architecture**: atrium shape, skylights, escalator layout, column style, floor pattern. Malls are
   photographed heavily: Google Maps photos, Commons, the mall's own website, news (openings,
   renovations).
4. **Enumerate branches** of the store or mall operator, then separate them by the layout and the view
   to the outside.

**Traps:** stores of one chain are fitted from the same kit. Seasonal displays move. Duty-free shops
look alike in every airport.

**Reachable:** a mall or the branch with a directory or co-location set (often with high confidence). Otherwise city.

## Transit: station, airport, vehicle on a route

**Recognise:** platforms, gates, departure boards, ticket machines, validators, route maps, wayfinding
signage, seat rows, grab rails.

**Fastest routes:**
1. **Station or terminal name** on signs, in the system's typeface and colours, plus line colours,
   station codes and platform numbers. Network signage is highly distinctive:
   - London Underground roundel and Johnston typeface.
   - New York subway coloured bullets with Helvetica.
   - Paris Métro Parisine typeface.
   - Station codes: Tokyo (G09), Singapore (NS24), Seoul station numbers.
   - Moscow Metro's ornate halls.
2. **Network map on the wall**: the full network, often with a "you are here" dot.
3. **Departure board**: the airlines, flight numbers, destinations and times. The set of destinations
   from one airport is almost a fingerprint, and a flight number plus a scheduled time identifies the
   airport and often the date (flight-history sites). Train boards work the same way with operator,
   train number and destinations.
4. **Airport identity**: gate-numbering style, signage design (each airport has its own system),
   distinctive carpets, art installations, lounges. Commons has dense categories per terminal.
5. **Vehicle interiors** (train, metro, tram, bus, ferry, aircraft): operator logos, seat-fabric
   (moquette) patterns, route maps above the doors, safety notices in the local language, ticket
   validators. The safety card on an aircraft gives the airline and aircraft type. An in-flight map
   shows the position at that moment.

**Traps:** a moving vehicle is a route, not a point. Answer the operator, line or route, and use the
window view plus timing for the position (radius = the stretch it could be on). Many airports share
the same signage vendor. Old photos may show retired signage.

**Reachable:** station or terminal (high confidence with the name plus matched photos). A vehicle: operator and
route, a point only with a window match.

## Venue or landmark: museum, place of worship, theatre, stadium, historic interior

**Recognise:** exhibits, labels, altars, iconostases, mihrabs, organs, stage and seating, vaulted or
decorated ceilings, period interiors.

**Fastest routes:**
1. **Search by image**, if the user agrees: famous interiors are well indexed. Use the full photo plus crops of
   the most distinctive elements (ceiling, altar, a specific artwork).
2. **Artwork route**: identify a painting or sculpture (read the wall label, or describe it in a keyword search), then
   find the collection that holds it. The collection gives the museum and sometimes the room. Titles are not unique: confirm
   the artist, the size and the image. Loans, touring exhibitions, and reproductions in hotels and homes can mislead.
3. **Worship spaces**:
   - Denomination and liturgy, iconography, inscription language, saint names.
   - Commons categories ("Interior of …") are very dense.
   - A mosque's **mihrab** wall faces the qibla. Once you know the compass direction of the room
     (window view or sun), `geo.py bearing <candidate> 21.4225,39.8262` must agree.
4. **Theatres, concert halls, stadiums**: seat colours, the proscenium, balcony shapes, ceiling, roof
   structure, advertising boards, banners (event name and date), scoreboards.
5. **List the venues** with `osm.py find`, or from Wikidata (`search.md`, encyclopedia photo pool)
   (`amenity=place_of_worship` + `religion=*` + `denomination=*`, `tourism=museum`, `amenity=theatre`).

**Traps:** many churches share the same neo-Gothic interior, and many stadiums the same bowl.
Renovations change colours.

**Reachable:** site, usually with high confidence (reference imagery is plentiful).

## Institution: school, university, hospital, office, government, library

**Recognise:** classrooms, lecture halls, corridors with notice boards, wards, reception desks, open-plan
offices, meeting rooms, shelving with call numbers.

**Fastest routes:**
1. **Name text**: wall signs, room plates, lecture slides, posters, notice boards (events give dates and
   addresses), patient information leaflets, visitor badges, mugs and lanyards.
2. **Room numbering schemes** (e.g. "B-2.14", "3F-305") and wayfinding colours identify a campus or
   hospital, and the floor directory in the lobby names the building.
3. **Health systems**: the NHS logo (and its Scottish and Welsh variants), national health-insurance
   posters, hospital-group branding, emergency department names (A&E, ER, 急诊, 救急).
4. **Library call numbers**:
   - Library of Congress (e.g. QA76.73): mostly US academic libraries.
   - Chinese Library Classification 中图法 (e.g. TP312): China.
   - Dewey: widespread. Japan uses NDC, Korea uses KDC.
5. **Fire notices** naming the assembly point, and **meeting rooms** named after local places.
6. **Enumerate**: `amenity=university|school|hospital|library`, `office=*`, Wikidata (universities and
   hospitals have coordinates and Commons categories).

**Traps and privacy:** never identify pupils, patients or staff. Minors need extra care, so use the
institution only, never people. Corporate offices reuse fit-outs worldwide.

**Reachable:** institution site, often with high confidence with a name plus matched photos.

## Car or taxi interior

- **Steering side**: shows the driving side of the car's market, not necessarily where it is (RHD
  imports in Russia's Far East, Japanese imports in NZ, Pakistan and East Africa).
- **Dashboard**: language, km/h vs mph, °C/°F, radio presets and RDS station names (regional).
- **Windscreen stickers**: toll transponders (E-ZPass, SunPass, FasTrak, Télépéage, Via-T, Hi-pass,
  ETC, FASTag, e-TAG); Swiss or Austrian motorway vignettes (most neighbours use e-vignettes now);
  city parking permits (zone and city); inspection stickers (Japanese 車検 sticker, US state stickers,
  Mexico City-area verification hologram).
- **Taxi**: meter design, licence card with the authority's name (redact the driver's name), fare table
  in local currency, partition design.
- **Window view**: decisive for the point, because the car interior only gives the region.

**Reachable:** region or city from the interior, a point only with the view.

## Screenshots, virtual tours, renders

- **UI chrome** tells the platform: Matterport and other 3D tours, Google indoor Street View, listing
  apps, game engines. A tour URL or ID is often findable. The platform's own map gives the place.
- **CGI renders** (architectural visualisations, AI images): over-perfect surfaces, impossible
  lighting, repeated textures, garbled text, warped geometry. The scripts do not read AI or C2PA markers, so judge by eye. A
  render may show a real **planned** building (developer marketing); search the project name.
- **Video stills**: find the source video. Later frames often show the exterior.

## Generic or unknown

Go through the whole clue catalogue (`indoor-clues.md`), then intersect country standards (`board.py apply --kind standards`).
Search distinctive strings, and describe the unusual features in the local language, as words and as pictures.
Use any window view. If nothing goes below country or region, say so, and report that level with a radius that covers it, the best
unverified lead if there is one, and the evidence that is still missing.

## Listing and review sites by country

Use your own web search or browser. These are leads for reference photos and addresses. Services run from China or Russia are
left out on purpose (SKILL.md, Privacy and safety), so expect weaker results for places there.

Worldwide: the venue's own site, Booking.com, Expedia, Hotels.com, Tripadvisor (travellers' photos), Airbnb, Vrbo, Google Maps photos, Foursquare.

| Country or region | Property and rental sites | Hotels, restaurants, reviews |
|---|---|---|
| United Kingdom | Rightmove, Zoopla, OnTheMarket, SpareRoom | Tripadvisor |
| Ireland | Daft.ie, MyHome.ie | |
| United States | Zillow, Redfin, Realtor.com, Apartments.com, StreetEasy (New York) | Yelp |
| Canada | Realtor.ca, Centris (Quebec) | Yelp |
| Germany, Austria | ImmobilienScout24, Immowelt, Kleinanzeigen, WG-Gesucht, willhaben (AT) | HRS |
| Switzerland | Homegate, ImmoScout24.ch, Flatfox | |
| France, Belgium, Netherlands | SeLoger, Leboncoin, PAP; Immoweb; Funda, Pararius | TheFork |
| Spain, Portugal, Italy | Idealista, Fotocasa; Imovirtual; Immobiliare.it, Casa.it | TheFork |
| Nordic countries | Hemnet, Blocket, Booli (SE); Finn.no (NO); Boligsiden (DK); Oikotie, Etuovi (FI) | |
| Central and Eastern Europe | Otodom (PL), Sreality (CZ), ingatlan.com (HU), imobiliare.ro (RO), Spitogatos (GR), DOM.RIA (UA) | |
| Turkey, Israel, Gulf | Sahibinden, Hepsiemlak; Yad2; Bayut, Property Finder | Zomato (AE) |
| India, Pakistan | MagicBricks, 99acres, Housing.com; Zameen.com | MakeMyTrip, Zomato |
| Japan, South Korea | SUUMO, LIFULL HOME'S; Zigbang, Dabang | Tabelog, Jalan, Rakuten Travel; Naver Map, Kakao Map |
| South-East Asia | PropertyGuru, DDproperty, Rumah123, Lamudi | Wongnai (TH), OpenRice |
| Latin America | ZAP Imóveis, QuintoAndar (BR); Inmuebles24 (MX); Zonaprop (AR) | |
| South Africa, Australia, New Zealand | Property24; realestate.com.au, Domain; Trade Me Property | |

Listings give the street or the building, a floor plan, and photos of every room and the view. One flat is often listed again in
later years with other photos.
