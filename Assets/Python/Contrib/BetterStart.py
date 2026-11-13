## BetterStart
##
## Reshapes the human player's starting area at the start of a new game into a good,
## but not perfect, start: a capital site on a plains hill by a river, food, hills and
## forests in its fat cross, food for about five more cities, and the early strategic
## and happiness resources close by.
##
## Every goal is soft and weighted; Light, Normal and Strong scale how many of them are
## met. All random numbers come from the game's synchronised random (getSorenRandNum),
## so the same map seed gives the same result.
##
## Shortcut:
##
##   ALT + CTRL + B     ask again (only on the first turn, before the capital is founded)
##
## Written for Python 2.4 (Civ4 BtS 3.19 + BUG 4.4) and Python 2.7 (OpenCiv4):
## no "with", no conditional expressions, no set literals, no any()/all().
##
## Copyright (c) 2026. Released under the GPLv2, as BUG.

from CvPythonExtensions import *
import BugCore
import BugData
import BugUtil
import CvUtil
import Popup as PyPopup

gc = CyGlobalContext()
options = BugCore.game.BetterStart

LEVEL_OFF = 0
LEVEL_LIGHT = 1
LEVEL_NORMAL = 2
LEVEL_STRONG = 3

SD_TABLE = "BetterStart"

POPUP_EVENT_ID = CvUtil.getNewEventID("BetterStart.Ask")
g_eventMgr = None

# Per level (index 0 unused): how far the capital may move, and how likely each soft
# goal is to be met.
MOVE_RADIUS = (0, 1, 2, 3)
P_GOAL = (0, 45, 72, 92)      # food, strategic and happiness resources (percent)
P_RIVER = (0, 45, 85, 100)    # a river past the capital
P_HILL_CAPITAL = (0, 55, 85, 100)
P_PLAINS_CAPITAL = (0, 55, 85, 100)
P_CENTER_BONUS = (0, 10, 25, 40)
P_FIX_FAR = (0, 50, 90, 100)  # peaks and plain desert outside the capital's fat cross
FIX_RADIUS = (0, 5, 6, 8)     # ... within this many plots of the capital (and the city sites)
PRODUCTION_TARGET = ((0, 0), (2, 3), (3, 4), (3, 4))  # hills and mine resources in the capital's fat cross
PRODUCTION_MAX = (0, 6, 5, 4)  # bare hills beyond this are flattened (Normal and Strong)
DRY_TILES_MAX = (0, 10, 7, 4)  # capital tiles not beside a river; more get a tributary
TRIBUTARIES = (0, 1, 2, 3)
P_COVER_BARE = (0, 40, 90, 100)  # bare capital tiles become river grassland or forest
P_MOVE_ELEPHANTS = (0, 50, 100, 100)
NEW_FLOOD_PLAINS = ((0, 0), (0, 0), (0, 2), (1, 3))
FOOD_CAPITAL = ((0, 0), (1, 2), (2, 2), (2, 3))
MAX_FLOOD_PLAINS = 7
MAX_SAME_BONUS = 2  # of one resource within VARIETY_RADIUS of the capital, placed ones included
VARIETY_RADIUS = 8

FAT_CROSS = []
for _dx in range(-2, 3):
	for _dy in range(-2, 3):
		if abs(_dx) != 2 or abs(_dy) != 2:
			FAT_CROSS.append((_dx, _dy))


## Initialisation and events

def init():
	pass

class BetterStartEvents:
	"Wires BetterStart to BUG's event manager (see Config/BetterStart.xml)."

	def __init__(self, eventManager):
		global g_eventMgr
		g_eventMgr = eventManager
		eventManager.addEventHandler("GameStart", self.onGameStart)
		eventManager.setPopupHandlers(POPUP_EVENT_ID, "BetterStart.Ask", beginPopup, applyPopup)

	def onGameStart(self, argsList):
		if not options.isEnabled():
			return
		if not canImprove(False):
			return
		if options.isAskAtStart():
			# deferred so the popup comes after the game's own start-up popups are queued
			BugUtil.deferCall(askLevel)
		elif options.getLevel() > LEVEL_OFF:
			# deferred too: BugData clears its tables during GameStart
			BugUtil.deferCall(improveDefault)

def improveDefault():
	if canImprove(False):
		improve(options.getLevel())

def askLevel():
	if g_eventMgr is not None:
		g_eventMgr.beginEvent(POPUP_EVENT_ID)

def doAsk(argsList=None):
	"Shortcut: ask again, if the start can still be improved."
	if canImprove(True):
		askLevel()

def beginPopup(argsList):
	popup = PyPopup.PyPopup(POPUP_EVENT_ID, EventContextTypes.EVENTCONTEXT_SELF)
	popup.setHeaderString(BugUtil.getPlainText("TXT_KEY_BETTERSTART_POPUP_HEADER"))
	body = BugUtil.getPlainText("TXT_KEY_BETTERSTART_POPUP_BODY")
	default = options.getLevel()
	if default > LEVEL_OFF:
		body = body + "\n\n" + BugUtil.getText("TXT_KEY_BETTERSTART_POPUP_DEFAULT", (levelName(default),))
	popup.setBodyString(body)
	for level in range(LEVEL_OFF, LEVEL_STRONG + 1):
		popup.addButton(levelName(level))
	popup.launch(False, PopupStates.POPUPSTATE_IMMEDIATE)

def applyPopup(playerID, userData, popupReturn):
	level = popupReturn.getButtonClicked()
	if level > LEVEL_OFF and level <= LEVEL_STRONG and canImprove(False):
		improve(level)

def levelName(level):
	names = BugUtil.getPlainText("TXT_KEY_BUG_OPT_BETTERSTART__LEVEL_LIST").split("|")
	if level >= 0 and level < len(names):
		return names[level]
	return str(level)

def isDone():
	try:
		return BugData.getTable(SD_TABLE).getValue("done")
	except:
		return False

def setDone(level):
	try:
		table = BugData.getTable(SD_TABLE)
		table["done"] = True
		table["level"] = level
	except:
		BugUtil.trace("BetterStart - could not store the done flag")

def canImprove(bTell):
	"True on the first turn of a single player game, before the active player has a city."
	game = gc.getGame()
	reason = None
	if game.isNetworkMultiPlayer() or game.isPbem() or game.isHotSeat():
		reason = "TXT_KEY_BETTERSTART_NOT_MULTIPLAYER"
	elif game.getGameTurn() != game.getStartTurn() or isDone():
		reason = "TXT_KEY_BETTERSTART_TOO_LATE"
	else:
		player = gc.getActivePlayer()
		if player is None or player.isNone() or player.getNumCities() > 0 or player.getNumUnits() == 0:
			reason = "TXT_KEY_BETTERSTART_TOO_LATE"
	if reason is not None:
		if bTell:
			BugUtil.alert(BugUtil.getPlainText(reason))
		return False
	return True

def improve(level, playerID=None):
	"Improves the start of the given (default: the active) player. Returns the Shaper used."
	if playerID is None:
		playerID = gc.getGame().getActivePlayer()
	shaper = Shaper(playerID, level)
	shaper.run()
	setDone(level)
	if not CyGame().isPitbossHost():
		try:
			CyCamera().JustLookAtPlot(gc.getMap().plot(shaper.cx, shaper.cy))
			if shaper.settler is not None and playerID == gc.getGame().getActivePlayer():
				CyInterface().selectUnit(shaper.settler, True, False, False)
		except:
			pass
	BugUtil.alert(BugUtil.getText("TXT_KEY_BETTERSTART_DONE", (levelName(level), shaper.summary())))
	return shaper


## The work

def info(type):
	return gc.getInfoTypeForString(type)

class Shaper:

	def __init__(self, playerID, level):
		self.level = max(LEVEL_LIGHT, min(LEVEL_STRONG, level))
		self.playerID = playerID
		self.player = gc.getPlayer(playerID)
		self.team = self.player.getTeam()
		self.game = gc.getGame()
		self.map = gc.getMap()
		self.W = self.map.getGridWidth()
		self.H = self.map.getGridHeight()
		self.log = []
		self.changes = {}

		self.GRASS = info("TERRAIN_GRASS")
		self.PLAINS = info("TERRAIN_PLAINS")
		self.DESERT = info("TERRAIN_DESERT")
		self.TUNDRA = info("TERRAIN_TUNDRA")
		self.SNOW = info("TERRAIN_SNOW")
		self.FOREST = info("FEATURE_FOREST")
		self.JUNGLE = info("FEATURE_JUNGLE")
		self.OASIS = info("FEATURE_OASIS")
		self.FLOOD_PLAINS = info("FEATURE_FLOOD_PLAINS")

		self.FOOD = self.bonuses(("BONUS_CORN", "BONUS_WHEAT", "BONUS_RICE", "BONUS_PIG", "BONUS_COW",
			"BONUS_SHEEP", "BONUS_BANANA", "BONUS_DEER", "BONUS_CLAM", "BONUS_FISH", "BONUS_CRAB"))
		self.LAND_FOOD = self.bonuses(("BONUS_CORN", "BONUS_WHEAT", "BONUS_RICE", "BONUS_PIG", "BONUS_COW",
			"BONUS_SHEEP", "BONUS_BANANA", "BONUS_DEER"))
		self.HAPPY = self.bonuses(("BONUS_IVORY", "BONUS_FUR", "BONUS_GOLD", "BONUS_GEMS", "BONUS_SILVER"))
		self.COPPER_HORSE = self.bonuses(("BONUS_COPPER", "BONUS_HORSE"))
		self.IRON = self.bonuses(("BONUS_IRON",))
		self.STONE_MARBLE = self.bonuses(("BONUS_STONE", "BONUS_MARBLE"))
		self.CENTER = self.bonuses(("BONUS_WINE", "BONUS_MARBLE", "BONUS_STONE", "BONUS_IVORY"))
		self.HILL_EXTRA = self.bonuses(("BONUS_GOLD", "BONUS_PIG"))
		self.IVORY = info("BONUS_IVORY")
		# worked with a mine: they count as production tiles, as hills do
		self.MINE = self.bonuses(("BONUS_IRON", "BONUS_COPPER", "BONUS_STONE", "BONUS_MARBLE", "BONUS_GOLD",
			"BONUS_SILVER", "BONUS_GEMS", "BONUS_COAL", "BONUS_ALUMINUM", "BONUS_URANIUM"))

	def bonuses(self, types):
		result = []
		for t in types:
			i = info(t)
			if i >= 0:
				result.append(i)
		return result

	def note(self, text):
		self.log.append(text)
		BugUtil.debug("BetterStart - %s", text)

	def count(self, what, n=1):
		self.changes[what] = self.changes.get(what, 0) + n

	def summary(self):
		order = ("moved", "river", "hills", "hills flattened", "forests", "grassland", "flood plains", "peaks", "desert",
			"lakes", "food", "resources", "elephants moved")
		parts = []
		for k in order:
			if self.changes.get(k):
				parts.append("%s %d" % (k, self.changes[k]))
		if not parts:
			return "-"
		return ", ".join(parts)

	# random numbers (synchronised)

	def rand(self, n):
		if n <= 1:
			return 0
		return self.game.getSorenRandNum(n, "BetterStart")

	def chance(self, percent):
		return self.rand(100) < percent

	def between(self, pair):
		lo, hi = pair
		return lo + self.rand(hi - lo + 1)

	def shuffled(self, items):
		items = list(items)
		for i in range(len(items) - 1, 0, -1):
			j = self.rand(i + 1)
			items[i], items[j] = items[j], items[i]
		return items

	# geometry (absolute coordinates may run past a wrapping edge)

	def plot(self, x, y):
		if self.map.isWrapX():
			x = x % self.W
		if self.map.isWrapY():
			y = y % self.H
		if x < 0 or y < 0 or x >= self.W or y >= self.H:
			return None
		p = self.map.plot(x, y)
		if p is None or p.isNone():
			return None
		return p

	def key(self, p):
		return p.getX() * 1000 + p.getY()

	def delta(self, x1, y1, x2, y2):
		dx = x2 - x1
		dy = y2 - y1
		if self.map.isWrapX():
			if dx > self.W / 2:
				dx -= self.W
			elif dx < -self.W / 2:
				dx += self.W
		if self.map.isWrapY():
			if dy > self.H / 2:
				dy -= self.H
			elif dy < -self.H / 2:
				dy += self.H
		return dx, dy

	def dist(self, x1, y1, x2, y2):
		"The game's plotDistance."
		dx, dy = self.delta(x1, y1, x2, y2)
		dx = abs(dx)
		dy = abs(dy)
		return max(dx, dy) + min(dx, dy) / 2

	def pdist(self, p, q):
		return self.dist(p.getX(), p.getY(), q.getX(), q.getY())

	def around(self, x, y, radius):
		"Plots within plotDistance radius."
		result = []
		for dx in range(-radius, radius + 1):
			for dy in range(-radius, radius + 1):
				if max(abs(dx), abs(dy)) + min(abs(dx), abs(dy)) / 2 <= radius:
					p = self.plot(x + dx, y + dy)
					if p is not None:
						result.append(p)
		return result

	def fatCross(self, x, y):
		result = []
		for dx, dy in FAT_CROSS:
			p = self.plot(x + dx, y + dy)
			if p is not None:
				result.append(p)
		return result

	# plot tests

	def isFood(self, p):
		return p.getBonusType(-1) in self.FOOD

	def isPlainDesert(self, p):
		return (p.getTerrainType() == self.DESERT and not p.isWater() and not p.isPeak()
			and p.getFeatureType() == -1 and p.getBonusType(-1) == -1)

	def isFree(self, p):
		"May be changed: land, not near another civ, no improvement (goody hut) or foreign unit."
		if p.isWater() or self.protected.has_key(self.key(p)):
			return False
		if p.getImprovementType() != -1 or p.isCity():
			return False
		for i in range(p.getNumUnits()):
			if p.getUnit(i).getOwner() != self.playerID:
				return False
		return True

	# the steps

	def run(self):
		self.findOthers()
		self.chooseCapital()
		self.chooseCitySites()
		self.buildZones()
		self.clearCapitalWater()
		self.shapeCapitalPlot()
		self.addRiver()
		self.addTributaries()
		self.fixPeaksAndDesert()
		self.moveElephants()
		self.shapeHills()
		self.placeResources()
		self.shapeFloodPlains()
		self.coverBareTiles()
		self.moveUnits()
		self.finish()

	def findOthers(self):
		self.old = self.player.getStartingPlot()
		if self.old is None or self.old.isNone():
			self.old = self.player.firstUnit(False)[0].plot()
		self.ox = self.old.getX()
		self.oy = self.old.getY()
		self.others = []
		for i in range(gc.getMAX_CIV_PLAYERS()):
			if i == self.playerID:
				continue
			other = gc.getPlayer(i)
			if not other.isAlive() or other.isBarbarian():
				continue
			s = other.getStartingPlot()
			if s is not None and not s.isNone():
				self.others.append(s)
		# keep away from the other civs' fat crosses (with a plot to spare)
		self.protected = {}
		for s in self.others:
			for p in self.around(s.getX(), s.getY(), 3):
				self.protected[self.key(p)] = True
		self.range = self.player.startingPlotRange()

	def chooseCapital(self):
		radius = MOVE_RADIUS[self.level]
		best = None
		bestScore = None
		for p in self.around(self.ox, self.oy, radius):
			if not self.capitalAllowed(p):
				continue
			score = self.capitalScore(p)
			if bestScore is None or score > bestScore:
				best = p
				bestScore = score
		if best is None:
			best = self.old
		self.capital = best
		self.cx = best.getX()
		self.cy = best.getY()
		if self.cx != self.ox or self.cy != self.oy:
			self.count("moved", self.pdist(self.old, best))
		self.note("capital %d,%d (start was %d,%d)" % (self.cx, self.cy, self.ox, self.oy))

	def capitalAllowed(self, p):
		if p.isWater() or p.isPeak() or p.getArea() != self.old.getArea():
			return False
		if not self.isFree(p) and not (p.getX() == self.ox and p.getY() == self.oy):
			return False
		for s in self.others:
			before = self.pdist(self.old, s)
			after = self.pdist(p, s)
			if after < before and after < self.range:
				return False
		return True

	def capitalScore(self, p):
		score = 0
		if p.isRiver():
			score += 30
		elif p.isFreshWater():
			score += 8
		if p.getBonusType(-1) == self.IVORY:
			score += 16  # settling on the elephants: happiness and a production tile in the centre
		if p.isHills():
			score += 12
			if p.getTerrainType() == self.PLAINS:
				score += 4
		if p.isCoastalLand():
			score -= 25
		for q in self.fatCross(p.getX(), p.getY()):
			if q.isWater():
				if q.isLake():
					score -= 4
				else:
					score -= 7
				continue
			score += 1
			if q.isPeak() or self.isPlainDesert(q):
				score -= 2
			t = q.getTerrainType()
			if t == self.TUNDRA or t == self.SNOW:
				score -= 2
			if self.isFood(q):
				score += 5
			if q.isRiver():
				score += 1
			if self.protected.has_key(self.key(q)):
				score -= 6
		missing = 21 - len(self.fatCross(p.getX(), p.getY()))
		score -= 10 * missing
		land = 0
		for q in self.around(p.getX(), p.getY(), 3):
			if not q.isWater():
				land += 1
		score += land / 2
		# away from the poles: never closer to one than the original start if it can be helped
		latitude = p.getLatitude()
		if latitude > 40:
			score -= latitude - 40
		if latitude > self.old.getLatitude():
			score -= 3 * (latitude - self.old.getLatitude())
		score -= 4 * self.pdist(self.old, p)
		score += self.rand(8)
		return score

	def chooseCitySites(self):
		"Five more city sites around the capital, 3 to 6 plots away and 3 apart."
		self.sites = [self.capital]
		candidates = []
		for p in self.around(self.cx, self.cy, 6):
			d = self.pdist(self.capital, p)
			if d < 3 or p.isWater() or p.getArea() != self.capital.getArea():
				continue
			if not self.isFree(p):
				continue
			tooNear = False
			for s in self.others:
				if self.pdist(p, s) < 5:
					tooNear = True
			if tooNear:
				continue
			score = 0
			for q in self.fatCross(p.getX(), p.getY()):
				if q.isWater():
					score += 0
				elif self.protected.has_key(self.key(q)):
					score -= 2
				else:
					score += 2
			score -= 3 * abs(d - 4)
			if p.isCoastalLand():
				score += 1
			if p.isRiver():
				score += 3
			score += self.rand(6)
			candidates.append((score, p))
		candidates.sort(lambda a, b: cmp(b[0], a[0]))
		for score, p in candidates:
			if len(self.sites) >= 6:
				break
			ok = True
			for s in self.sites:
				if self.pdist(p, s) < 3:
					ok = False
					break
			if ok:
				self.sites.append(p)
		self.note("city sites %s" % ", ".join(["%d,%d" % (s.getX(), s.getY()) for s in self.sites]))

	def buildZones(self):
		self.capitalBFC = {}
		for p in self.fatCross(self.cx, self.cy):
			self.capitalBFC[self.key(p)] = True
		self.siteKeys = {}
		for s in self.sites:
			self.siteKeys[self.key(s)] = True
		# where land is made nicer: the six fat crosses and the capital's surroundings
		self.zone = {}
		for p in self.around(self.cx, self.cy, 4):
			self.zone[self.key(p)] = p
		for s in self.sites:
			for p in self.fatCross(s.getX(), s.getY()):
				self.zone[self.key(p)] = p
		# where peaks and plain desert go: further out
		self.fixZone = {}
		for p in self.around(self.cx, self.cy, FIX_RADIUS[self.level]):
			self.fixZone[self.key(p)] = p
		for p in self.zone.values():
			self.fixZone[self.key(p)] = p

	def zonePlots(self):
		result = []
		for p in self.zone.values():
			if self.isFree(p) or (p.getX() == self.ox and p.getY() == self.oy):
				result.append(p)
		return result

	def capitalBFCPlots(self):
		result = []
		for p in self.fatCross(self.cx, self.cy):
			if p.getX() == self.cx and p.getY() == self.cy:
				continue
			if self.isFree(p) or (p.getX() == self.ox and p.getY() == self.oy):
				result.append(p)
		return result

	def clearCapitalWater(self):
		"No lake or oasis in the capital's fat cross."
		for p in self.fatCross(self.cx, self.cy):
			if self.protected.has_key(self.key(p)):
				continue
			if p.isWater() and p.isLake():
				p.setPlotType(PlotTypes.PLOT_LAND, True, True)
				p.setTerrainType(self.GRASS, True, True)
				self.count("lakes")
			elif p.getFeatureType() == self.OASIS:
				p.setFeatureType(-1, 0)
				if p.getBonusType(-1) == -1:
					p.setTerrainType(self.PLAINS, True, True)
				self.count("lakes")

	def shapeCapitalPlot(self):
		p = self.capital
		if p.getBonusType(-1) == self.IVORY:
			if p.getFeatureType() != -1:
				p.setFeatureType(-1, 0)
			self.note("capital on the elephants")
			return
		if not p.isHills() and self.chance(P_HILL_CAPITAL[self.level]):
			p.setPlotType(PlotTypes.PLOT_HILLS, True, True)
			self.count("hills")
		if p.getTerrainType() != self.PLAINS and self.chance(P_PLAINS_CAPITAL[self.level]):
			if p.getBonusType(-1) == -1 or p.getTerrainType() == self.DESERT:
				p.setTerrainType(self.PLAINS, True, True)
		if p.getFeatureType() != -1:
			p.setFeatureType(-1, 0)

	## rivers

	# A vertex (a, b) is the south-west corner of plot (a, b). A river edge runs between
	# two neighbouring vertices: the south edge of a plot is its N-of-river edge, its east
	# edge its W-of-river edge.

	def edgePlots(self, v, w):
		if v[1] == w[1]:
			a = min(v[0], w[0])
			return self.plot(a, v[1]), self.plot(a, v[1] - 1)
		b = min(v[1], w[1])
		return self.plot(v[0] - 1, b), self.plot(v[0], b)

	def edgeIsRiver(self, v, w):
		if v[1] == w[1]:
			p = self.plot(min(v[0], w[0]), v[1])
			return p is not None and p.isNOfRiver()
		p = self.plot(v[0] - 1, min(v[1], w[1]))
		return p is not None and p.isWOfRiver()

	def vertexPlots(self, v):
		a, b = v
		return (self.plot(a - 1, b - 1), self.plot(a, b - 1), self.plot(a - 1, b), self.plot(a, b))

	def vertexNeighbours(self, v):
		a, b = v
		return ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1))

	def vertexTouchesWater(self, v):
		for p in self.vertexPlots(v):
			if p is not None and p.isWater():
				return True
		return False

	def vertexOnRiver(self, v):
		for w in self.vertexNeighbours(v):
			if self.edgeIsRiver(v, w):
				return True
		return False

	def edgeAllowed(self, v, w):
		p, q = self.edgePlots(v, w)
		if p is None or q is None or p.isWater() or q.isWater():
			return False
		if self.protected.has_key(self.key(p)) or self.protected.has_key(self.key(q)):
			return False
		return not self.edgeIsRiver(v, w)

	def vertexFar(self, v, limit):
		return self.dist(self.cx, self.cy, v[0], v[1]) > limit

	def addRiver(self):
		if self.capital.isRiver():
			self.note("capital is already on a river")
			return
		if not self.chance(P_RIVER[self.level]):
			return
		cx, cy = self.cx, self.cy
		corners = [(cx, cy), (cx + 1, cy), (cx + 1, cy + 1), (cx, cy + 1)]
		pairs = []
		for i in range(4):
			c1 = corners[i]
			c2 = corners[(i + 1) % 4]
			pairs.append((c1, c2))
			pairs.append((c2, c1))
		best = None
		for c1, c2 in self.shuffled(pairs):
			if self.vertexTouchesWater(c1) or self.vertexTouchesWater(c2) or not self.edgeAllowed(c1, c2):
				continue
			down = self.downstream(c2, c1)
			if down is None:
				continue
			score = len(down) * 10
			if len(down) < 3:
				score += 15  # a river should cross some of the fat cross
			score += self.rand(12)
			if best is None or score < best[0]:
				best = (score, c1, c2, down)
		if best is None:
			# no sea or river to flow into nearby: a short river that runs into the ground
			for c1, c2 in self.shuffled(pairs):
				if self.vertexTouchesWater(c1) or self.vertexTouchesWater(c2) or not self.edgeAllowed(c1, c2):
					continue
				down = self.wander(c2, [c1, c2], 3 + self.rand(3))
				best = (0, c1, c2, down)
				break
		if best is None:
			self.note("no room for a river")
			return
		score, c1, c2, down = best
		path = [c1, c2] + down
		up = self.wander(c1, path, 2 + self.rand(3))
		up.reverse()
		path = up + path
		self.drawRiver(path)
		self.count("river", len(path) - 1)
		self.note("river of %d edges" % (len(path) - 1))

	def downstream(self, start, avoid, limit=8, maxDepth=12):
		"Shortest way from start to the sea, a lake or another river (within limit plots)."
		previous = {start: None, avoid: avoid}
		frontier = [start]
		depth = 0
		while frontier and depth < maxDepth:
			depth += 1
			nextFrontier = []
			for v in frontier:
				for w in self.shuffled(self.vertexNeighbours(v)):
					if previous.has_key(w) or self.vertexFar(w, limit):
						continue
					if not self.edgeAllowed(v, w):
						continue
					previous[w] = v
					if self.vertexTouchesWater(w) or self.vertexOnRiver(w):
						path = [w]
						u = v
						while u != start:
							path.append(u)
							u = previous[u]
						path.reverse()
						return path
					nextFrontier.append(w)
			frontier = nextFrontier
		return None

	def hasRiverEdge(self, p):
		"A river runs along one of the plot's four sides (what a farmer or a cottage sees)."
		if p.isNOfRiver() or p.isWOfRiver():
			return True
		west = self.plot(p.getX() - 1, p.getY())
		north = self.plot(p.getX(), p.getY() + 1)
		return (west is not None and west.isWOfRiver()) or (north is not None and north.isNOfRiver())

	def dryCapitalTiles(self):
		result = {}
		for p in self.capitalBFCPlots():
			if not p.isWater() and not self.hasRiverEdge(p):
				result[self.key(p)] = p
		return result

	def addTributaries(self):
		"Side streams through the capital's fat cross until few of its tiles are dry."
		if not self.capital.isRiver():
			return
		for n in range(TRIBUTARIES[self.level]):
			dry = self.dryCapitalTiles()
			if len(dry) <= DRY_TILES_MAX[self.level]:
				return
			best = None
			for a in range(self.cx - 2, self.cx + 4):
				for b in range(self.cy - 2, self.cy + 4):
					v = (a, b)
					if self.vertexTouchesWater(v) or self.vertexOnRiver(v):
						continue
					path = self.downstream(v, v, 3, 6)
					if path is None:
						continue
					path = [v] + path
					wet = {}
					for i in range(len(path) - 1):
						for q in self.edgePlots(path[i], path[i + 1]):
							if q is not None and dry.has_key(self.key(q)):
								wet[self.key(q)] = True
					gain = len(wet)
					if gain < 2:
						continue
					score = gain * 10 - len(path) * 2 + self.rand(8)
					if best is None or score > best[0]:
						best = (score, path, gain)
			if best is None:
				return
			score, path, gain = best
			self.drawRiver(path)
			self.count("river", len(path) - 1)
			self.note("tributary of %d edges waters %d tiles" % (len(path) - 1, gain))

	def wander(self, start, used, steps):
		"A few edges from start away from the capital, through dry land not yet used."
		path = []
		seen = {}
		for v in used:
			seen[v] = True
		v = start
		for i in range(steps):
			choices = []
			for w in self.vertexNeighbours(v):
				if seen.has_key(w) or self.vertexTouchesWater(w) or self.vertexOnRiver(w):
					continue
				if not self.edgeAllowed(v, w):
					continue
				d = self.dist(self.cx, self.cy, w[0], w[1])
				choices.append((-d * 4 - self.rand(5), w))
			if not choices:
				break
			choices.sort()
			w = choices[0][1]
			path.append(w)
			seen[w] = True
			v = w
		return path

	def drawRiver(self, path):
		riverID = self.map.getNextRiverID()
		self.map.incrementNextRiverID()
		for i in range(len(path) - 1):
			v = path[i]
			w = path[i + 1]
			dx = w[0] - v[0]
			dy = w[1] - v[1]
			if dx == 1:
				p = self.plot(v[0], v[1])
				p.setNOfRiver(True, CardinalDirectionTypes.CARDINALDIRECTION_EAST)
			elif dx == -1:
				p = self.plot(w[0], v[1])
				p.setNOfRiver(True, CardinalDirectionTypes.CARDINALDIRECTION_WEST)
			elif dy == 1:
				p = self.plot(v[0] - 1, v[1])
				p.setWOfRiver(True, CardinalDirectionTypes.CARDINALDIRECTION_NORTH)
			else:
				p = self.plot(v[0] - 1, w[1])
				p.setWOfRiver(True, CardinalDirectionTypes.CARDINALDIRECTION_SOUTH)
			if p.getRiverID() == -1:
				p.setRiverID(riverID)

	## land

	def fixPeaksAndDesert(self):
		plots = []
		for p in self.fixZone.values():
			if self.isFree(p) or (p.getX() == self.ox and p.getY() == self.oy):
				plots.append(p)
		for p in plots:
			inCapital = self.capitalBFC.has_key(self.key(p))
			if not inCapital and not self.chance(P_FIX_FAR[self.level]):
				continue
			if p.isPeak():
				p.setPlotType(PlotTypes.PLOT_HILLS, True, True)
				if p.getTerrainType() == self.DESERT:
					p.setTerrainType(self.PLAINS, True, True)
				if self.chance(40) and p.canHaveFeature(self.FOREST):
					p.setFeatureType(self.FOREST, 0)
				self.count("peaks")
			elif self.isPlainDesert(p):
				if p.isHills() or self.chance(60):
					p.setTerrainType(self.PLAINS, True, True)
				else:
					p.setTerrainType(self.GRASS, True, True)
				self.count("desert")

	def isGrassOrPlains(self, p):
		t = p.getTerrainType()
		return t == self.GRASS or t == self.PLAINS

	def isProduction(self, p):
		"A tile that will carry a mine: a hill, or a mine resource."
		return p.isHills() or p.getBonusType(-1) in self.MINE

	def moveElephants(self):
		"Elephants belong under the capital or outside its fat cross."
		if self.IVORY < 0 or not self.chance(P_MOVE_ELEPHANTS[self.level]):
			return
		ring = []
		for p in self.around(self.cx, self.cy, 5):
			if not self.capitalBFC.has_key(self.key(p)) and self.pdist(p, self.capital) >= 3:
				ring.append(p)
		for p in self.capitalBFCPlots():
			if p.getBonusType(-1) == self.IVORY:
				p.setBonusType(-1)
				moved = self.place([self.IVORY], ring, "resources", near=p)
				if moved is None:
					self.note("elephants at %d,%d removed (no room outside the fat cross)" % (p.getX(), p.getY()))
				else:
					self.count("resources", -1)
					self.count("elephants moved")

	def shapeHills(self):
		"Three or four production tiles (hills and mine resources) in the capital's fat cross."
		plots = self.capitalBFCPlots()
		have = 0
		for p in plots:
			if self.isProduction(p):
				have += 1
		target = self.between(PRODUCTION_TARGET[self.level])
		if have < target:
			candidates = []
			for p in plots:
				if p.isHills() or p.isPeak() or not self.isGrassOrPlains(p):
					continue
				if p.getBonusType(-1) != -1 or p.getFeatureType() == self.FLOOD_PLAINS:
					continue
				weight = self.rand(10)
				if p.getFeatureType() == self.FOREST:
					weight += 6
				if not self.hasRiverEdge(p):
					weight += 4  # keep the river tiles for cottages and farms
				if self.pdist(p, self.capital) == 2:
					weight += 3
				candidates.append((-weight, p))
			candidates.sort(lambda a, b: cmp(a[0], b[0]))
			for weight, p in candidates:
				if have >= target:
					break
				p.setPlotType(PlotTypes.PLOT_HILLS, True, True)
				have += 1
				self.count("hills")
		elif self.level >= LEVEL_NORMAL and have > PRODUCTION_MAX[self.level]:
			# too many: flatten bare hills (no resource on them), forest stays
			for p in self.shuffled(plots):
				if have <= PRODUCTION_MAX[self.level]:
					break
				if p.isHills() and p.getBonusType(-1) == -1:
					p.setPlotType(PlotTypes.PLOT_LAND, True, True)
					have -= 1
					self.count("hills flattened")

	def coverBareTiles(self):
		"No bare tile in the capital's fat cross: river grassland, or forest."
		plots = self.capitalBFCPlots()
		if self.level >= LEVEL_NORMAL:
			for p in plots:
				if p.getFeatureType() == self.JUNGLE and p.getBonusType(-1) == -1 and self.chance(50):
					p.setFeatureType(self.FOREST, 0)
					self.count("forests")
		for p in plots:
			if p.isWater() or p.isPeak() or p.getBonusType(-1) != -1 or p.getFeatureType() != -1:
				continue
			if not self.chance(P_COVER_BARE[self.level]):
				continue
			if p.isFlatlands() and self.hasRiverEdge(p) and self.isGrassOrPlains(p):
				if p.getTerrainType() == self.PLAINS:
					p.setTerrainType(self.GRASS, True, True)
					self.count("grassland")
			elif p.canHaveFeature(self.FOREST):
				p.setFeatureType(self.FOREST, 0)
				self.count("forests")

	def shapeFloodPlains(self):
		# desert along a river floods, as the map scripts do it
		for p in self.zonePlots():
			if (p.getTerrainType() == self.DESERT and p.isFlatlands() and p.getFeatureType() == -1
					and p.canHaveFeature(self.FLOOD_PLAINS)):
				p.setFeatureType(self.FLOOD_PLAINS, 0)
				self.count("flood plains")
		add = self.between(NEW_FLOOD_PLAINS[self.level])
		if add <= 0:
			return
		plots = self.capitalBFCPlots()
		have = 0
		candidates = []
		for p in plots:
			if p.getFeatureType() == self.FLOOD_PLAINS:
				have += 1
			elif (p.isFlatlands() and p.isRiver() and p.getFeatureType() == -1 and p.getBonusType(-1) == -1
					and self.isGrassOrPlains(p)):
				candidates.append(p)
		for p in self.shuffled(candidates):
			if add <= 0 or have >= MAX_FLOOD_PLAINS:
				break
			old = p.getTerrainType()
			p.setTerrainType(self.DESERT, True, True)
			if p.canHaveFeature(self.FLOOD_PLAINS):
				p.setFeatureType(self.FLOOD_PLAINS, 0)
				have += 1
				add -= 1
				self.count("flood plains")
			else:
				p.setTerrainType(old, True, True)

	## resources

	def bonusFits(self, b, p, terrain, plotType, feature, bIgnoreLatitude):
		"CvPlot::canHaveBonus for the plot as it would be after a change."
		bi = gc.getBonusInfo(b)
		if plotType == PlotTypes.PLOT_PEAK or plotType == PlotTypes.PLOT_OCEAN:
			return False
		if feature != -1:
			if not bi.isFeature(feature) or not bi.isFeatureTerrain(terrain):
				return False
		elif not bi.isTerrain(terrain):
			return False
		if plotType == PlotTypes.PLOT_HILLS:
			if not bi.isHills():
				return False
		elif not bi.isFlatlands():
			return False
		if bi.isNoRiverSide() and p.isRiverSide():
			return False
		if bi.getMinAreaSize() != -1 and p.area().getNumTiles() < bi.getMinAreaSize():
			return False
		if not bIgnoreLatitude:
			latitude = p.getLatitude()
			if latitude > bi.getMaxLatitude() or latitude < bi.getMinLatitude():
				return False
		return True

	def variants(self, p, mustHill, changeHills=True):
		"Ways to change a plot for a resource, with what each costs."
		terrain = p.getTerrainType()
		plotType = p.getPlotType()
		feature = p.getFeatureType()
		terrains = [(terrain, 0)]
		if terrain == self.GRASS:
			terrains.append((self.PLAINS, 2))
		elif terrain == self.PLAINS:
			terrains.append((self.GRASS, 2))
		features = [(feature, 0)]
		if feature == self.FOREST or feature == self.JUNGLE:
			features.append((-1, 1))
		elif feature == -1 and (terrain == self.TUNDRA or terrain == self.GRASS or terrain == self.PLAINS):
			features.append((self.FOREST, 1))
		if feature == self.FLOOD_PLAINS or feature == self.OASIS:
			return []
		plotTypes = [(plotType, 0)]
		if not changeHills and not mustHill:
			pass
		elif plotType == PlotTypes.PLOT_HILLS:
			plotTypes.append((PlotTypes.PLOT_LAND, 3))
		else:
			plotTypes.append((PlotTypes.PLOT_HILLS, 2))
		result = []
		for t, tc in terrains:
			for f, fc in features:
				for pt, pc in plotTypes:
					if mustHill and pt != PlotTypes.PLOT_HILLS:
						continue
					result.append((tc + fc + pc, t, pt, f))
		return result

	def bonusCounts(self):
		"How many of each resource there are around the capital."
		counts = {}
		for p in self.around(self.cx, self.cy, VARIETY_RADIUS):
			b = p.getBonusType(-1)
			if b != -1:
				counts[b] = counts.get(b, 0) + 1
		return counts

	def place(self, kinds, plots, what, mustHill=False, near=None, changeHills=True, flatOnly=False):
		"Puts one resource of the given kinds on the plot that needs the fewest changes."
		if near is None:
			near = self.capital
		counts = self.bonusCounts()
		allowed = []
		for b in kinds:
			if counts.get(b, 0) < MAX_SAME_BONUS:
				allowed.append(b)
		best = None
		for p in plots:
			if p.getBonusType(-1) != -1 or p.isPeak() or p.isWater():
				continue
			if flatOnly and p.isHills():
				continue
			if self.siteKeys.has_key(self.key(p)) or not self.isFree(p):
				continue
			for cost, t, pt, f in self.variants(p, mustHill, changeHills):
				for b in allowed:
					fits = self.bonusFits(b, p, t, pt, f, False)
					penalty = 0
					if not fits and self.level >= LEVEL_STRONG:
						fits = self.bonusFits(b, p, t, pt, f, True)
						penalty = 4
					if not fits:
						continue
					# variety: a kind already around costs more
					score = cost * 10 + penalty + self.pdist(p, near) + self.rand(8) + 12 * counts.get(b, 0)
					if best is None or score < best[0]:
						best = (score, p, b, t, pt, f)
		if best is None:
			self.note("no plot for %s" % what)
			return None
		score, p, b, t, pt, f = best
		if p.getPlotType() != pt:
			p.setPlotType(pt, True, True)
			if pt == PlotTypes.PLOT_HILLS:
				self.count("hills")
		if p.getTerrainType() != t:
			p.setTerrainType(t, True, True)
		if p.getFeatureType() != f:
			p.setFeatureType(f, 0)
		if p.canHaveBonus(b, True):
			p.setBonusType(b)
			self.count(what)
			self.note("%s: %s at %d,%d" % (what, gc.getBonusInfo(b).getType(), p.getX(), p.getY()))
			return p
		self.note("%s did not fit at %d,%d" % (gc.getBonusInfo(b).getType(), p.getX(), p.getY()))
		return None

	def countIn(self, plots, kinds):
		n = 0
		for p in plots:
			if p.getBonusType(-1) in kinds:
				n += 1
		return n

	def placeResources(self):
		pGoal = P_GOAL[self.level]
		capitalPlots = self.capitalBFCPlots()

		# the capital's own tile
		if self.capital.getBonusType(-1) == -1 and self.chance(P_CENTER_BONUS[self.level]):
			for b in self.shuffled(self.CENTER):
				if self.capital.canHaveBonus(b, self.level >= LEVEL_STRONG):
					self.capital.setBonusType(b)
					self.count("resources")
					self.note("capital on %s" % gc.getBonusInfo(b).getType())
					break

		# food in the capital's fat cross
		target = self.between(FOOD_CAPITAL[self.level])
		have = self.countIn(self.fatCross(self.cx, self.cy), self.FOOD)
		while have < target:
			if self.chance(pGoal + 10):
				# flat land only: a pig or sheep hill would be one production tile too many
				self.place(self.LAND_FOOD, capitalPlots, "food", changeHills=False, flatOnly=True)
			have += 1

		# food for cities 2 to 6; one of cities 2 and 3 is a great person site
		gpSite = 1 + self.rand(2)
		for i in range(1, len(self.sites)):
			s = self.sites[i]
			plots = []
			for p in self.fatCross(s.getX(), s.getY()):
				if not self.capitalBFC.has_key(self.key(p)):
					plots.append(p)
			if i <= 2:
				target = 1
				if i == gpSite:
					target = 2 + self.rand(2)
			else:
				target = 2
			have = self.countIn(plots, self.FOOD)
			while have < target:
				if self.chance(pGoal):
					self.place(self.LAND_FOOD, plots, "food", near=s, changeHills=False)
				have += 1

		# close, but outside the capital's fat cross: for city 2 or 3, and the capital keeps
		# its three or four production tiles
		near4 = []
		near5 = []
		for p in self.around(self.cx, self.cy, 5):
			if self.capitalBFC.has_key(self.key(p)):
				continue
			d = self.pdist(p, self.capital)
			if d <= 4:
				near4.append(p)
			near5.append(p)

		# copper or horse close
		if self.countIn(self.around(self.cx, self.cy, 4), self.COPPER_HORSE) == 0 and self.chance(pGoal):
			self.place(self.shuffled(self.COPPER_HORSE)[:1] + self.COPPER_HORSE, near4, "resources")
		# iron close
		if self.countIn(self.around(self.cx, self.cy, 6), self.IRON) == 0 and self.chance(pGoal - 10):
			self.place(self.IRON, near5, "resources")
		# one or two early happiness resources
		target = 1
		if self.chance(35 + 10 * self.level):
			target = 2
		have = self.countIn(self.around(self.cx, self.cy, 4), self.HAPPY)
		while have < target:
			if self.chance(pGoal):
				self.place(self.shuffled(self.HAPPY), near4, "resources")
			have += 1
		# stone or marble on a hill
		haveStone = False
		for p in self.around(self.cx, self.cy, 4):
			if p.getBonusType(-1) in self.STONE_MARBLE and p.isHills():
				haveStone = True
		if not haveStone and self.chance(pGoal - 5):
			self.place(self.shuffled(self.STONE_MARBLE), near4, "resources", True)

	## units, sight and the map

	def moveUnits(self):
		self.settler = None
		if self.cx == self.ox and self.cy == self.oy:
			return
		before = []
		for p in self.around(self.ox, self.oy, 6):
			if p.isRevealed(self.team, False):
				before.append(p)
		units = []
		unit, it = self.player.firstUnit(False)
		while unit:
			# (the game scatters a human's other starting units over the start's fat cross)
			if not unit.isDead() and self.dist(unit.getX(), unit.getY(), self.ox, self.oy) <= 2:
				units.append(unit)
			unit, it = self.player.nextUnit(it, False)
		for unit in units:
			unit.setXY(self.cx, self.cy, False, True, True)
		self.settler = None
		for unit in units:
			if unit.isFound():
				self.settler = unit
				break
		self.player.setStartingPlot(self.capital, True)
		for p in self.around(self.cx, self.cy, 2):
			p.setRevealed(self.team, True, False, -1)
		for p in before:
			if not p.isVisible(self.team, False) and self.pdist(p, self.capital) > 2:
				p.setRevealed(self.team, False, False, -1)

	def finish(self):
		# Areas: setPlotType(..., True, ...) already recalculated them where land and
		# water changed, as the World Builder does. (A full CyMap().recalculateAreas()
		# here would lose the areas' unit counts.)
		try:
			self.map.updateMinOriginalStartDist(self.capital.area())
		except:
			pass
		self.map.updateFog()
		self.map.updateMinimapColor()
		CyInterface().setDirty(InterfaceDirtyBits.GlobeLayer_DIRTY_BIT, True)
		CyInterface().setDirty(InterfaceDirtyBits.MinimapSection_DIRTY_BIT, True)
		CyInterface().setDirty(InterfaceDirtyBits.SelectionButtons_DIRTY_BIT, True)
		self.note("done: " + self.summary())
