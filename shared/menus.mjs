// What every counter on campus sells, when, and for how many Machaas. Used by the interface and checked by both servers.
// kind: food and drink go into the bag and are eaten anywhere, a thing is a keepsake, a service is done at once.
const FOOD = 'food', DRINK = 'drink', THING = 'thing', SERVICE = 'service';
const items = new Map();
const def = (kind, carry, rows) => { for (const [id, name, price, veg, note] of rows) items.set(id, {id, name, price, note: note ?? '', veg, kind, carry}); };

def(DRINK, 'cup', [
  ['chai', 'Chai', 10, true, 'Strong, sweet, with ginger'], ['filter-coffee', 'Filter coffee', 12, true, 'Frothy, in a steel tumbler'], ['black-coffee', 'Black coffee', 14, true, 'For the night before the end-sems'],
  ['lemon-tea', 'Lemon tea', 10, true], ['badam-milk', 'Badam milk', 16, true, 'Warm, with saffron'], ['hot-chocolate', 'Hot chocolate', 22, true, 'Made for monsoon evenings'], ['rasam-cup', 'Pepper rasam', 8, true, 'Hot, sour, clears the head']]);
def(DRINK, 'glass', [
  ['lime-soda', 'Fresh lime soda', 12, true, 'Sweet, salt or both'], ['ginger-lime', 'Ginger lime', 12, true], ['kokum', 'Kokum juice', 12, true, 'Punarpuli, the coast in a glass'], ['sugarcane', 'Sugarcane juice', 14, true, 'Pressed with lime and ginger'],
  ['buttermilk', 'Masala buttermilk', 8, true], ['lassi', 'Sweet lassi', 16, true], ['mango-shake', 'Mango milkshake', 24, true], ['chikoo-shake', 'Chikoo milkshake', 22, true], ['watermelon-juice', 'Watermelon juice', 16, true], ['mosambi', 'Mosambi juice', 18, true],
  ['pineapple-juice', 'Pineapple juice', 16, true], ['cold-coffee', 'Cold coffee', 24, true, 'With a scoop of ice cream'], ['butterfruit-shake', 'Butterfruit shake', 26, true, 'Avocado, the local favourite']]);
def(DRINK, 'bottle', [['water', 'Water bottle', 5, true], ['cola', 'Cold cola', 12, true], ['mango-drink', 'Mango drink', 10, true], ['sports-drink', 'Sports drink', 18, true]]);
def(DRINK, 'fruit', [['tender-coconut', 'Tender coconut', 18, true, 'Cut open in front of you']]);
def(FOOD, 'plate', [
  ['idli-vada', 'Idli vada', 14, true, 'Two idlis, one vada, sambar and chutney'], ['masala-dosa', 'Masala dosa', 20, true, 'Crisp, with potato palya'], ['set-dosa', 'Set dosa', 18, true, 'Three soft ones with saagu'], ['neer-dosa', 'Neer dosa', 18, true, 'Thin as paper, with coconut chutney'],
  ['mangalore-buns', 'Mangalore buns', 12, true, 'Sweet banana puris with sambar'], ['goli-baje', 'Goli baje', 12, true, 'Hot fritters with coconut chutney'], ['poori-saagu', 'Poori saagu', 16, true], ['poha', 'Poha', 12, true, 'With peanuts and lemon'], ['upma', 'Upma', 10, true], ['kesari-bath', 'Kesari bath', 10, true],
  ['aloo-paratha', 'Aloo paratha', 18, true, 'With curd and pickle'], ['veg-thali', 'Veg meals', 28, true, 'Rice, chapati, sambar, rasam, palya, curd, papad'], ['fish-thali', 'Fish curry meals', 38, false, 'Boiled rice with coastal fish curry'], ['chicken-thali', 'Chicken meals', 38, false],
  ['rajma-chawal', 'Rajma chawal', 24, true], ['chole-bhature', 'Chole bhature', 26, true], ['paneer-naan', 'Paneer butter masala, naan', 34, true], ['dal-khichdi', 'Dal khichdi', 22, true, 'When nothing else helps'], ['curd-rice', 'Curd rice', 16, true], ['veg-pulao', 'Veg pulao and raita', 24, true],
  ['chicken-biryani', 'Chicken biryani', 38, false, 'Sunday special, sold every day'], ['egg-biryani', 'Egg biryani', 30, false], ['kori-rotti', 'Kori rotti', 34, false, 'Crisp rice wafers in chicken curry'], ['ghee-roast', 'Chicken ghee roast', 40, false, 'Kundapura style, fiery red'], ['egg-bhurji', 'Egg bhurji pav', 20, false],
  ['dal-pakwan', 'Dal pakwan', 20, true, 'Crisp bread, soft dal'], ['kadhi-chawal', 'Sindhi kadhi chawal', 24, true], ['koki', 'Koki with curd', 16, true, 'Onion flatbread'], ['sai-bhaji', 'Sai bhaji and rice', 22, true],
  ['pav-bhaji', 'Pav bhaji', 22, true, 'Extra butter without asking'], ['pani-puri', 'Pani puri', 12, true, 'Six, one after the other'], ['masala-puri', 'Masala puri', 14, true], ['sev-puri', 'Sev puri', 14, true], ['dahi-puri', 'Dahi puri', 16, true], ['samosa', 'Samosa', 8, true, 'With green chutney'],
  ['bread-omelette', 'Bread omelette', 16, false], ['cheese-toast', 'Chilli cheese toast', 18, true], ['veg-sandwich', 'Grilled veg sandwich', 18, true], ['momos', 'Veg momos', 20, true, 'With the red chutney'], ['chicken-momos', 'Chicken momos', 24, false], ['gobi-manchurian', 'Gobi manchurian', 22, true], ['chicken-65', 'Chicken 65', 28, false],
  ['fries', 'Peri peri fries', 20, true], ['pizza-slice', 'Pizza slice', 24, true], ['chocolate-cake', 'Chocolate cake slice', 22, true], ['pancakes', 'Pancakes', 26, false]]);
def(FOOD, 'bowl', [
  ['noodles', 'Masala noodles', 15, true, 'Two minutes, more or less'], ['cheese-noodles', 'Cheese masala noodles', 22, true], ['egg-noodles', 'Egg masala noodles', 20, false], ['veg-fried-rice', 'Veg fried rice', 24, true], ['chicken-fried-rice', 'Chicken fried rice', 30, false], ['hakka-noodles', 'Hakka noodles', 24, true],
  ['fruit-bowl', 'Cut fruit bowl', 14, true, 'With chaat masala'], ['pasta', 'Red sauce pasta', 28, true], ['sweet-corn', 'Buttered sweet corn', 12, true], ['gulab-jamun', 'Gulab jamun', 12, true], ['payasam', 'Payasam', 12, true, 'With cashews'], ['gadbad', 'Gadbad ice cream', 30, true, 'Three scoops, fruit, jelly, nuts: invented down the road']]);
def(FOOD, 'wrap', [
  ['paneer-roll', 'Paneer roll', 24, true], ['chicken-roll', 'Chicken roll', 28, false], ['egg-roll', 'Egg roll', 20, false], ['shawarma', 'Chicken shawarma', 28, false, 'The queue is worth it'], ['veg-burger', 'Veg burger', 22, true], ['chicken-burger', 'Chicken burger', 28, false], ['vada-pav', 'Vada pav', 12, true], ['veg-puff', 'Veg puff', 9, true, 'Warm from the oven'],
  ['egg-puff', 'Egg puff', 11, false], ['chicken-puff', 'Chicken puff', 14, false], ['cream-bun', 'Cream bun', 10, true], ['bun-maska', 'Bun maska', 10, true, 'Made to be dipped in chai'], ['brownie', 'Walnut brownie', 18, true]]);
def(FOOD, 'packet', [['chips', 'Banana chips', 10, true, 'Fried in coconut oil'], ['biscuits', 'Biscuits', 6, true], ['bhel', 'Bhel puri', 12, true, 'In a paper cone'], ['churmuri', 'Churmuri', 10, true, 'Puffed rice, onion, raw mango'], ['peanuts', 'Masala peanuts', 6, true], ['chocolate', 'Chocolate bar', 12, true]]);
def(FOOD, 'cone', [['ice-cream', 'Ice cream cone', 12, true], ['kulfi', 'Kulfi', 12, true], ['butterscotch', 'Butterscotch cone', 14, true]]);
def(FOOD, 'fruit', [['banana', 'Bananas', 5, true, 'The small sweet ones'], ['apple', 'Apple', 8, true], ['guava', 'Guava with chilli salt', 7, true], ['orange', 'Orange', 7, true]]);
def(THING, '', [
  ['umbrella', 'Umbrella', 90, undefined, 'June to September you will not regret it'], ['blue-pen', 'Blue pen', 5], ['notebook', 'Long notebook', 12], ['lab-record', 'Lab record', 18, undefined, 'Due tomorrow'], ['observation-book', 'Observation book', 12], ['graph-sheets', 'Graph sheets', 5], ['drafter', 'Mini drafter', 60, undefined, 'Engineering graphics, first year only'],
  ['calculator', 'Scientific calculator', 80], ['sticky-notes', 'Sticky notes', 8], ['highlighters', 'Highlighter set', 15], ['exam-kit', 'Exam kit', 25, undefined, 'Pens, pencil, eraser, scale, hope'], ['id-lanyard', 'ID card lanyard', 10],
  ['bucket-mug', 'Bucket and mug', 30, undefined, 'Hostel life starts here'], ['room-lock', 'Room lock', 25], ['extension-board', 'Extension board', 40, undefined, 'One socket, four chargers'], ['mosquito-bat', 'Mosquito bat', 45], ['slippers', 'Bathroom slippers', 20], ['detergent', 'Detergent', 10], ['bedsheet', 'Bedsheet', 45], ['fairy-lights', 'Fairy lights', 30],
  ['shuttlecocks', 'Tube of shuttlecocks', 35], ['cricket-ball', 'Tennis cricket ball', 12], ['sports-socks', 'Sports socks', 15], ['jersey', 'Team jersey', 75], ['swim-goggles', 'Swimming goggles', 40],
  ['campus-hoodie', 'Campus hoodie', 120, undefined, 'Worn in April at 34 degrees'], ['campus-tee', 'Campus T-shirt', 70], ['campus-cap', 'Campus cap', 40], ['campus-mug', 'Campus mug', 35], ['keychain', 'Key ring', 15], ['sticker-pack', 'Laptop stickers', 12], ['postcard', 'Sunset postcard', 8], ['tote-bag', 'Tote bag', 30]]);
def(SERVICE, '', [
  ['print-notes', 'Print last year’s notes', 10, undefined, 'Forty pages, both sides'], ['photocopy', 'Photocopy', 5], ['spiral-binding', 'Spiral binding', 15], ['hard-binding', 'Project report binding', 40], ['lamination', 'Lamination', 8], ['passport-photos', 'Passport photos', 15, undefined, 'Eyes open this time'], ['poster-print', 'Fest poster print', 25],
  ['wash-fold', 'Wash and fold', 20, undefined, 'Back tomorrow, mostly your own'], ['ironing', 'Ironing', 8], ['dry-clean', 'Blazer dry cleaning', 30, undefined, 'Placement season'], ['haircut', 'Haircut', 30], ['beard-trim', 'Beard trim', 15], ['head-massage', 'Head massage', 25, undefined, 'Five minutes without assignments'],
  ['send-parcel', 'Send a parcel home', 30], ['collect-parcel', 'Collect a parcel', 5, undefined, 'Show the message on your phone'], ['gift-wrap', 'Gift wrapping', 10], ['shoe-repair', 'Shoe repair', 12], ['recharge', 'Phone recharge', 15], ['restring', 'Racket restringing', 35]]);
/** What the counter says when a service is done. */
const DONE = {'print-notes': 'Forty warm pages. Exam at nine.', photocopy: 'Copied. The original is still in the machine, take it.', 'spiral-binding': 'Bound. It almost looks finished.', 'hard-binding': 'Black cover, gold letters. It is a report now.', lamination: 'Sealed for life.', 'passport-photos': 'Eight photos, one good.', 'poster-print': 'Printed. Mind the wet ink.',
  'wash-fold': 'Tag 214. Come back tomorrow.', ironing: 'Crisp.', 'dry-clean': 'Ready for the interview.', haircut: 'Fresh cut.', 'beard-trim': 'Sharp.', 'head-massage': 'You feel like a new person.', 'send-parcel': 'On its way home.', 'collect-parcel': 'Signed and yours.', 'gift-wrap': 'Wrapped with a bow.', 'shoe-repair': 'Good for another semester.', recharge: 'Recharged.', restring: 'Tight as a drum.'};

// ---- counters: title, line, opening hours, lists. A list with hours of its own is only served then.
const MESS = {breakfast: [7, 9.75], lunch: [12, 14.5], tea: [16.5, 18], dinner: [19, 21.75]};
const mess = (title, line, breakfast, lunch, dinner, tea = 'chai samosa bun-maska') => ({title, line, lists: [[...MESS.breakfast, breakfast], [...MESS.lunch, lunch], [...MESS.tea, tea], [...MESS.dinner, dinner]]});
const shop = (title, line, from, to, list) => ({title, line, lists: [[from, to, list]]});
const courier = shop('Courier counter', 'Parcels in, parcels out', 9, 20, 'collect-parcel send-parcel gift-wrap');
const COUNTERS = {
  'adithya-counter': mess('Adithya Mess', 'Coastal kitchen', 'idli-vada mangalore-buns upma filter-coffee', 'fish-thali veg-thali curd-rice buttermilk', 'neer-dosa kori-rotti veg-thali rasam-cup'),
  'ananya-counter': mess('Ananya Mess', 'Home food, both Indias', 'poha aloo-paratha idli-vada chai', 'veg-thali rajma-chawal curd-rice buttermilk', 'veg-pulao dal-khichdi paneer-naan payasam'),
  'annapoorna-counter': mess('Annapoorna Mess', 'South Indian side', 'idli-vada masala-dosa kesari-bath filter-coffee', 'veg-thali curd-rice rasam-cup payasam', 'set-dosa veg-thali neer-dosa buttermilk', 'goli-baje filter-coffee chai'),
  'annapoorna-counter-2': mess('Annapoorna Mess', 'North Indian side', 'aloo-paratha poori-saagu poha chai', 'rajma-chawal chole-bhature lassi', 'paneer-naan dal-khichdi gulab-jamun', 'samosa chai lassi'),
  'apoorva-counter': mess('Apoorva Mess', 'The big hall', 'poori-saagu idli-vada bread-omelette chai', 'veg-thali chicken-thali veg-pulao buttermilk', 'chicken-biryani egg-biryani paneer-naan gulab-jamun'),
  'apoorva-chaat': shop('Chaat counter', 'Say how spicy', 16, 22, 'pani-puri masala-puri sev-puri dahi-puri bhel sweet-corn pav-bhaji'),
  'ashraya-counter': mess('Ashraya Mess', 'Plates of steel', 'upma poha mangalore-buns chai', 'veg-thali rajma-chawal curd-rice', 'dal-khichdi egg-bhurji veg-thali badam-milk'),
  'sindhi-counter': mess('Sindhi Mess', 'Sindhi kitchen since forever', 'dal-pakwan koki poha chai', 'kadhi-chawal sai-bhaji lassi', 'koki paneer-naan kadhi-chawal gulab-jamun'),
  'cafeteria-counter': shop('MIT Cafeteria', 'Between two lectures', 8, 19, 'veg-thali chicken-biryani masala-dosa samosa veg-sandwich chai filter-coffee lime-soda'),
  'cafe-counter': shop('Campus Cafe', 'The good coffee', 8.5, 21, 'filter-coffee cold-coffee hot-chocolate cheese-toast brownie chocolate-cake'),
  'cafe-south-counter': shop('Cafe by Block 22', 'Verandah seats', 9, 23, 'cold-coffee filter-coffee veg-sandwich pasta fries brownie'),
  'forest-cafe-counter': shop('Cafe by the forest path', 'Half way up, half way down', 8, 23, 'chai lemon-tea hot-chocolate cheese-toast momos pancakes'),
  'fast-food-counter': shop('Fast food cafe', 'Rolls and fried things', 11, 23, 'chicken-roll paneer-roll egg-roll shawarma fries cola'),
  'fast-food-counter-2': shop('Fast food cafe', 'Burgers', 11, 23, 'veg-burger chicken-burger chicken-65 fries pizza-slice cola'),
  'fc1-counter': shop('Food Court 1 snacks', 'Open late', 10, 23, 'veg-fried-rice chicken-fried-rice gobi-manchurian momos shawarma lime-soda gadbad'),
  'fc2-counter': shop('Food Court 2 snacks', 'Downhill for dinner', 10, 23, 'chicken-biryani hakka-noodles chicken-65 pav-bhaji chicken-momos mango-shake kulfi'),
  'library-canteen-counter': shop('Library Canteen', 'Whisper your order', 9, 22, 'chai black-coffee samosa veg-puff bun-maska bread-omelette'),
  'library-canteen-counter-2': shop('Library Canteen', 'Juices', 9, 22, 'mosambi watermelon-juice pineapple-juice kokum ginger-lime fruit-bowl'),
  'poornima-counter': shop('Poornima Canteen', 'Coastal and quick', 8, 22, 'neer-dosa goli-baje fish-thali ghee-roast kokum chai'),
  'noodle-point-counter': shop('Noodle Point', 'Slurping allowed', 11, 23.5, 'noodles cheese-noodles egg-noodles hakka-noodles veg-fried-rice cola'),
  'maggi-counter': shop('Noodle stall', 'Behind the lecture halls', 9, 20, 'noodles cheese-noodles egg-noodles bread-omelette chai'),
  'tea-counter': shop('Tea stall', 'Gossip is free', 6, 23, 'chai lemon-tea badam-milk bun-maska biscuits goli-baje'),
  'plaza-canteen': shop('Chai and Noodles', 'The heart of the plaza', 6, 25, 'chai noodles egg-noodles samosa vada-pav bread-omelette'),
  canteen: shop('Chai and Noodles', 'The heart of the plaza', 0, 24, 'chai noodles umbrella'),
  'plaza-juice': shop('Juice stall', 'Fresh, no ice if you ask', 9, 23, 'sugarcane mosambi watermelon-juice butterfruit-shake chikoo-shake kokum lime-soda'),
  'plaza-fruit': shop('Fruits', 'Picked this morning', 8, 22, 'banana apple guava orange fruit-bowl tender-coconut'),
  'plaza-bakery': shop('Bakery', 'Follow the smell', 7, 22, 'veg-puff egg-puff chicken-puff cream-bun chocolate-cake brownie cold-coffee'),
  'plaza-store': shop('General store', 'Everything a room needs', 8, 23, 'umbrella bucket-mug room-lock extension-board mosquito-bat slippers detergent bedsheet water'),
  'plaza-mart': shop('Campus mart', 'Midnight snacks, bought early', 8, 23, 'chips churmuri peanuts chocolate biscuits mango-drink water ice-cream butterscotch umbrella'),
  'plaza-stationery': shop('Stationery', 'Submission tomorrow?', 8.5, 21, 'blue-pen notebook observation-book lab-record graph-sheets drafter calculator highlighters sticky-notes'),
  'plaza-print': shop('Print shop', 'Forty people, one printer', 8.5, 21.5, 'print-notes photocopy spiral-binding lamination passport-photos'),
  'plaza-laundry': shop('Laundry', 'Bring it before it walks', 8, 20, 'wash-fold ironing dry-clean detergent'),
  'plaza-salon': shop('Salon', 'Next please', 9, 21, 'haircut beard-trim head-massage'),
  'plaza-merch': shop('Merchandise', 'Take the campus home', 10, 21, 'campus-hoodie campus-tee campus-cap campus-mug keychain sticker-pack postcard'),
  'merch-counter': shop('Campus Merch Store', 'Hoodies, mugs and more', 10, 19, 'campus-hoodie campus-tee tote-bag campus-mug keychain postcard'),
  'campus-store-counter': shop('Campus Store', 'By the hostels', 8, 22, 'exam-kit notebook id-lanyard fairy-lights umbrella chips cola recharge shoe-repair'),
  'fc1-sportswear': shop('Sportswear', 'Before the inter-hostel finals', 10, 21, 'jersey sports-socks shuttlecocks cricket-ball swim-goggles restring sports-drink'),
  'courier-counter': courier, 'courier-counter-2': courier, 'courier-counter-3': courier,
  'omxerox-counter': shop('Print and photocopy', 'Unit notes in stock', 8, 20, 'print-notes photocopy lamination poster-print blue-pen'),
  'classicxerox-counter': shop('Print and binding', 'Reports while you wait', 8, 20, 'print-notes spiral-binding hard-binding lamination exam-kit'),
  'xerox-counter': shop('Copy shop', 'Next to the tea', 8.5, 22, 'photocopy print-notes spiral-binding passport-photos graph-sheets')
};
/** For a counter that is newer than this table. */
const ANY = shop('Counter', 'Small things', 8, 22, 'chai samosa biscuits water');

const print = h => { const m = Math.round(h % 24 * 60); return Math.floor(m / 60) + ':' + String(m % 60).padStart(2, '0'); };
const within = (h, [from, to]) => h >= from && h < to || h + 24 < to;
export const itemById = id => items.get(id) ?? null;
export const allItems = () => [...items.values()];
/** Everything a counter ever sells, whatever the hour. */
export const sells = (spot, id) => (COUNTERS[spot] ?? ANY).lists.some(l => l[2].split(' ').includes(id));
/**
 * The menu at a counter: {title, line, hours, open, opens, items:[{id, name, price, note, veg, kind, carry}]}.
 * spot: a shop spot or its id. While it is closed the list of the next opening is shown. Null for what is no counter.
 */
export function menuFor(spot, hour = 12) {
  const id = typeof spot === 'string' ? spot : spot?.kind === 'shop' ? spot.id : null, c = COUNTERS[id] ?? (id ? ANY : null);
  if (!c) return null;
  hour = (hour % 24 + 24) % 24;
  const now = c.lists.find(l => within(hour, l)), next = now ?? c.lists.find(l => l[0] > hour) ?? c.lists[0];
  return {title: c === ANY && spot.label || c.title, line: c.line, hours: c.lists.map(l => print(l[0]) + ' to ' + print(l[1])).join(', '), open: !!now, opens: print(next[0]), items: next[2].split(' ').map(i => items.get(i))};
}
export const served = id => DONE[id] ?? 'Done.';
/** Most pieces of one kind in a bag. */
export const BAG = 9;
/** How long somebody is seen eating. */
export const EAT_MS = 6000;
