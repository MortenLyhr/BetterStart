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
PRODUCTION_MAX = (0, 6, 4, 4)  # bare hills beyond this are flattened (Normal and Strong)
DRY_TILES_MAX = (0, 10, 7, 4)  # capital tiles not beside a river; more get a tributary
TRIBUTARIES = (0, 1, 2, 3)
OPEN_HILLS = ((0, 0), (1, 1), (1, 2), (1, 2))  # capital hills a worker can mine at once
P_COVER_BARE = (0, 40, 90, 100)  # bare capital tiles become river grassland or forest
P_MOVE_OUT = (0, 50, 100, 100)  # elephants, calendar and late resources leave the capital's fat cross
OUTER_RIVERS = (0, 0, 1, 2)     # rivers through the dry land around the capital's fat cross
P_SEA_SITE = (0, 40, 75, 100)   # a coastal city 2 with seafood, the high-food (National Epic) site
SEA_SITE_RADIUS = 8
P_DRY_RICE = 25                 # rice away from fresh water, percent of the time
P_GRASS_CAPITAL = (0, 0, 70, 100)  # flat plains without a resource in the capital become grassland
NEW_FLOOD_PLAINS = ((0, 0), (0, 0), (0, 2), (1, 3))
# The capital's two food tiles: a wet grain (corn, rice or wheat by a river or lake) and an
# animal (cow, pig or sheep; a pig or sheep may be on a hill). With wheat, two flood plains.
P_CAPITAL_GRAIN = (0, 60, 90, 100)
P_CAPITAL_ANIMAL = (0, 40, 80, 95)
CAPITAL_FOOD_MAX = 2            # more than this leaves the capital's fat cross (Normal and Strong)
WHEAT_FLOOD_PLAINS = 2
P_CAPITAL_MINE_RESOURCE = (0, 15, 30, 45)  # one capital hill carries gold, silver, copper or iron
GEMS_LATITUDE = 20              # gems only this near the equator, or where the map has gems
GEMS_NEAR = 10                  # ... within this many plots
P_GEMS = 30                     # and then only now and then
P_COPPER_HORSE = (0, 35, 55, 65)  # strategic resources close by are likely, never certain
P_IRON = (0, 25, 45, 55)
P_STONE_MARBLE = (0, 25, 35, 45)
WIDE_RADIUS = (0, 6, 9, 11)      # how far out plains, tundra and forests are touched up
P_RIVER_PLAINS = (0, 40, 75, 90)  # plains by a river become grassland or flood plains
P_DRY_PLAINS = (0, 25, 45, 60)    # plains away from rivers become grassland
P_TUNDRA_FOREST = (0, 40, 65, 80)  # bare tundra gets (snowy) forest
P_FOREST_SPRINKLE = (0, 5, 8, 12)  # some more forest out there, more next to forest
FOREST_SNOWY = 2                   # the snowy one of the forest's three art varieties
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
		eventManager.addEventHandler("OnLoad", self.onLoad)
		eventManager.addEventHandler("gameUpdate", self.onGameUpdate)
		eventManager.setPopupHandlers(POPUP_EVENT_ID, "BetterStart.Ask", beginPopup, applyPopup)

	def onGameStart(self, argsList):
		global g_units
		g_units = []
		startOfGame()

	def onLoad(self, argsList):
		global g_units
		g_units = None

	def onGameUpdate(self, argsList):
		if isNewMap():
			newMap()

def startOfGame():
	if not options.isEnabled():
		return
	if not canImprove(False):
		return
	# deferred so the popup comes after the game's own start-up popups are queued
	BugUtil.deferCall(beginStart)

def beginStart():
	if not canImprove(False):
		return
	rememberUnits()
	if options.isAskAtStart():
		askLevel()
	elif options.getLevel() > LEVEL_OFF:
		improveDefault()


## Regenerate Map, and where the done mark is kept
##
## The game menu's Regenerate Map (CvGame::regenerateMap in the SDK's CvGame.cpp) makes a new
## map and new starting units on the first turn, but sends no GameStart, so nothing told this
## mod. What does show it: every unit the player had is gone, as regenerateMap kills them all
## and makes new ones, and a new unit never gets an old one's id (FFreeListTrashArray::add in
## the SDK counts its ids up). So the ids of the units at the start are kept, and on the first
## turn a game update that finds none of them left starts again as on a new game. (The
## unitCreated event would say it at once, but it is off unless USE_ON_UNIT_CREATED_CALLBACK
## is set in PythonCallbackDefines.xml.)
##
## The done mark is in the player's units' script data, not in BugData: the menu shows
## Regenerate Map only while the game's and every plot's script data is empty
## (CvDLLButtonPopup::launchMainMenuPopup in the SDK), and BugData writes the game's at the
## next save (OnPreSave), so a mark there took the button away at the first autosave. A unit's
## script data is in the save, the menu does not look at it, and regenerateMap's new units
## come without it.

UNIT_MARK = "BetterStart"

g_units = None   # the ids looked for; None: not taken from the game yet, []: none

def playerUnits(player):
	units = []
	unit, it = player.firstUnit(False)
	while unit is not None and not unit.isNone():
		units.append(unit)
		unit, it = player.nextUnit(it, False)
	return units

def rememberUnits():
	global g_units
	g_units = [unit.getID() for unit in playerUnits(gc.getActivePlayer())]

def isNewMap():
	global g_units
	if g_units is not None and len(g_units) == 0:
		return False
	game = gc.getGame()
	if game.getGameTurn() != game.getStartTurn() or not game.isFinalInitialized():
		return False
	player = gc.getActivePlayer()
	if player is None or player.isNone() or player.getNumUnits() == 0:
		return False
	if player.getNumCities() > 0 or game.isNetworkMultiPlayer() or game.isPbem() or game.isHotSeat():
		g_units = []
		return False
	if g_units is None:
		# (a game loaded on its first turn: its units are the start's)
		rememberUnits()
		return False
	for id in g_units:
		if not player.getUnit(id).isNone():
			return False
	return True

def newMap():
	"After Regenerate Map: the new units carry no done mark; start again as on a new game."
	global g_units
	g_units = []
	startOfGame()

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
	# The usual choice first: a popup's first button has the focus (Return picks it), so it
	# should be the one the player usually wants; the others after it in their order.
	levels = range(LEVEL_OFF, LEVEL_STRONG + 1)
	if default > LEVEL_OFF and default in levels:
		levels = [default] + [l for l in levels if l != default]
	g_buttonLevels[:] = levels
	for level in levels:
		popup.addButton(levelName(level))
	popup.launch(False, PopupStates.POPUPSTATE_IMMEDIATE)

g_buttonLevels = []   # the level of each of the popup's buttons, in their order

def applyPopup(playerID, userData, popupReturn):
	button = popupReturn.getButtonClicked()
	if button < 0 or button >= len(g_buttonLevels):
		return
	level = g_buttonLevels[button]
	if level > LEVEL_OFF and level <= LEVEL_STRONG and canImprove(False):
		improve(level)

def levelName(level):
	names = BugUtil.getPlainText("TXT_KEY_BUG_OPT_BETTERSTART__LEVEL_LIST").split("|")
	if level >= 0 and level < len(names):
		return names[level]
	return str(level)

def isDone():
	"Whether the active player's start was improved: one of its units carries the mark."
	player = gc.getActivePlayer()
	if player is not None and not player.isNone():
		for unit in playerUnits(player):
			if unit.getScriptData().startswith(UNIT_MARK):
				return True
	# (a save of an earlier Better Start, which kept the mark in BugData; findTable makes no table)
	try:
		table = BugData.findTable(SD_TABLE)
		return table is not None and table.hasValue("done") and table.getValue("done")
	except:
		return False

def setDone(level, playerID):
	"Marks the player's units (those whose script data is free) as improved at this level."
	for unit in playerUnits(gc.getPlayer(playerID)):
		if not unit.getScriptData():
			unit.setScriptData("%s %d" % (UNIT_MARK, level))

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
	setDone(level, playerID)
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
		self.RICE = info("BONUS_RICE")
		self.SEAFOOD = self.bonuses(("BONUS_FISH", "BONUS_CLAM", "BONUS_CRAB"))
		self.GOOD_FOOD = self.bonuses(("BONUS_CORN", "BONUS_WHEAT", "BONUS_RICE", "BONUS_PIG"))
		self.GRAIN = self.bonuses(("BONUS_CORN", "BONUS_RICE", "BONUS_WHEAT"))
		self.ANIMAL = self.bonuses(("BONUS_COW", "BONUS_PIG", "BONUS_SHEEP"))
		self.WHEAT = info("BONUS_WHEAT")
		self.GEMS = info("BONUS_GEMS")
		self.CAPITAL_MINE = self.bonuses(("BONUS_GOLD", "BONUS_SILVER", "BONUS_COPPER", "BONUS_IRON"))
		# not for the capital's fat cross: elephants (unless the capital sits on them), the
		# calendar resources and those of later eras
		self.MOVE_OUT = self.bonuses(("BONUS_IVORY", "BONUS_DYE", "BONUS_SILK", "BONUS_SPICES", "BONUS_SUGAR",
			"BONUS_INCENSE", "BONUS_BANANA", "BONUS_URANIUM", "BONUS_OIL", "BONUS_ALUMINUM", "BONUS_COAL"))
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
		order = ("moved", "river", "hills", "hills flattened", "hills cleared", "jungle cleared", "grain watered", "forests", "grassland", "flood plains", "peaks", "desert",
			"lakes", "food", "seafood", "resources", "moved out")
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
		self.addOuterRivers()
		self.fixPeaksAndDesert()
		self.moveOut()
		self.placeCapitalFood()
		self.shapeHills()
		self.placeCapitalMine()
		self.placeResources()
		self.shapeHills()  # again: what was placed since may have tipped the count
		self.shapeFloodPlains()
		self.coverBareTiles()
		self.removeJungle()
		self.clearSomeHills()
		self.shapeSurroundings()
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

	def octant(self, p):
		"Which of eight directions from the capital a plot lies in (0 to 7)."
		dx, dy = self.delta(self.cx, self.cy, p.getX(), p.getY())
		if dx == 0 and dy == 0:
			return -1
		# the eight sectors by the signs and the larger of |dx| and |dy|
		if abs(dx) >= 2 * abs(dy):
			if dx > 0:
				return 0
			return 4
		if abs(dy) >= 2 * abs(dx):
			if dy > 0:
				return 2
			return 6
		if dx > 0 and dy > 0:
			return 1
		if dx < 0 and dy > 0:
			return 3
		if dx < 0:
			return 5
		return 7

	def siteCandidate(self, p, radius):
		d = self.pdist(self.capital, p)
		if d < 3 or d > radius or p.isWater() or p.getArea() != self.capital.getArea():
			return None
		if not self.isFree(p):
			return None
		for s in self.others:
			if self.pdist(p, s) < 5:
				return None
		score = 0
		for q in self.fatCross(p.getX(), p.getY()):
			if q.isWater():
				score += 0
			elif self.protected.has_key(self.key(q)):
				score -= 2
			else:
				score += 2
		score -= 3 * abs(d - 4)
		if p.isRiver():
			score += 3
		return score

	def seaWaterPlots(self, s):
		"Coast and ocean in a site's fat cross that could take seafood."
		result = []
		for q in self.fatCross(s.getX(), s.getY()):
			if q.isWater() and not q.isLake() and not self.protected.has_key(self.key(q)) and q.getBonusType(-1) == -1:
				result.append(q)
		return result

	def chooseCitySites(self):
		"Five more city sites around the capital, 3 to 6 plots away, 3 apart and spread out."
		self.sites = [self.capital]
		self.seaSite = None
		# a coastal city 2 for seafood, if the sea is near
		if self.chance(P_SEA_SITE[self.level]):
			best = None
			for p in self.around(self.cx, self.cy, SEA_SITE_RADIUS):
				if not p.isCoastalLand():
					continue
				score = self.siteCandidate(p, SEA_SITE_RADIUS)
				if score is None:
					continue
				water = len(self.seaWaterPlots(p))
				if water < 3:
					continue
				score += min(water, 8) * 2 + self.rand(6)
				if best is None or score > best[0]:
					best = (score, p)
			if best is not None:
				self.seaSite = best[1]
				self.sites.append(self.seaSite)
		candidates = []
		for p in self.around(self.cx, self.cy, 6):
			score = self.siteCandidate(p, 6)
			if score is None:
				continue
			if p.isCoastalLand():
				score += 1
			candidates.append((score + self.rand(6), p))
		while len(self.sites) < 6:
			# re-scored each time: a direction that already has a site counts against
			used = {}
			for s in self.sites[1:]:
				o = self.octant(s)
				used[o] = used.get(o, 0) + 1
			best = None
			for score, p in candidates:
				ok = True
				for s in self.sites:
					if self.pdist(p, s) < 3:
						ok = False
						break
				if not ok:
					continue
				o = self.octant(p)
				score -= 8 * used.get(o, 0) + 3 * (used.get((o + 1) % 8, 0) + used.get((o + 7) % 8, 0))
				if best is None or score > best[0]:
					best = (score, p)
			if best is None:
				break
			self.sites.append(best[1])
		self.note("city sites %s%s" % (", ".join(["%d,%d" % (s.getX(), s.getY()) for s in self.sites]),
			(self.seaSite is not None and " (city 2 by the sea)") or ""))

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
		"A plains hill without forest or jungle, as far as a resource on it allows."
		p = self.capital
		b = p.getBonusType(-1)
		if b == self.IVORY:
			self.note("capital on the elephants")
		elif not p.isHills() and self.chance(P_HILL_CAPITAL[self.level]):
			if b == -1 or self.bonusFits(b, p, p.getTerrainType(), PlotTypes.PLOT_HILLS, p.getFeatureType(), True):
				p.setPlotType(PlotTypes.PLOT_HILLS, True, True)
				self.count("hills")
		if b != self.IVORY and p.getTerrainType() != self.PLAINS and self.chance(P_PLAINS_CAPITAL[self.level]):
			if b == -1 or self.bonusFits(b, p, self.PLAINS, p.getPlotType(), p.getFeatureType(), True):
				p.setTerrainType(self.PLAINS, True, True)
		if p.getFeatureType() != -1:
			p.setFeatureType(-1, 0)
		# a resource that grew in the jungle or forest just removed: the terrain it grows on in the open
		if b != -1 and not self.bonusFits(b, p, p.getTerrainType(), p.getPlotType(), -1, True):
			for t in (self.PLAINS, self.GRASS):
				if self.bonusFits(b, p, t, p.getPlotType(), -1, True):
					p.setTerrainType(t, True, True)
					break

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

	def addOuterRivers(self):
		"Rivers through the dry land around the capital's fat cross, for the next cities."
		for n in range(OUTER_RIVERS[self.level]):
			dry = {}
			for p in self.around(self.cx, self.cy, 6):
				if (not self.capitalBFC.has_key(self.key(p)) and not p.isWater() and self.isFree(p)
						and not self.hasRiverEdge(p)):
					dry[self.key(p)] = True
			sources = []
			for a in range(self.cx - 6, self.cx + 8):
				for b in range(self.cy - 6, self.cy + 8):
					d = self.dist(self.cx, self.cy, a, b)
					if d >= 3 and d <= 7:
						sources.append((a, b))
			best = None
			for v in self.shuffled(sources):
				if self.vertexTouchesWater(v) or self.vertexOnRiver(v):
					continue
				path = self.downstream(v, v, 9, 12)
				if path is None or len(path) < 3:
					continue
				path = [v] + path
				wet = {}
				for i in range(len(path) - 1):
					for q in self.edgePlots(path[i], path[i + 1]):
						if q is not None and dry.has_key(self.key(q)):
							wet[self.key(q)] = True
				gain = len(wet)
				if gain < 3:
					continue
				score = gain * 10 - len(path) + self.rand(10)
				if best is None or score > best[0]:
					best = (score, path, gain)
			if best is None:
				return
			score, path, gain = best
			# a little further upstream, away from the capital
			up = self.wander(path[0], path, 2 + self.rand(3))
			up.reverse()
			path = up + path
			self.drawRiver(path)
			self.count("river", len(path) - 1)
			self.note("river of %d edges near the capital waters %d tiles" % (len(path) - 1, gain))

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
					self.addForest(p)
				self.count("peaks")
			elif self.isPlainDesert(p):
				if p.isHills() or self.chance(60):
					p.setTerrainType(self.PLAINS, True, True)
				else:
					p.setTerrainType(self.GRASS, True, True)
				self.count("desert")
			elif (p.getTerrainType() == self.DESERT and p.getFeatureType() == -1 and p.getBonusType(-1) != -1
					and gc.getBonusInfo(p.getBonusType(-1)).isTerrain(self.PLAINS)):
				# a resource on desert that also grows on plains (iron, stone, gold, ...)
				p.setTerrainType(self.PLAINS, True, True)
				self.count("desert")

	def addForest(self, p):
		"Forest as the map scripts grow it (its look by latitude), snowy on tundra and snow."
		t = p.getTerrainType()
		if t == self.TUNDRA or t == self.SNOW:
			p.setFeatureType(self.FOREST, FOREST_SNOWY)
		else:
			p.setFeatureType(self.FOREST, -1)

	def isGrassOrPlains(self, p):
		t = p.getTerrainType()
		return t == self.GRASS or t == self.PLAINS

	def isProduction(self, p):
		"A tile that will carry a mine: a hill (unless it is a food tile, a pig or sheep hill), or a mine resource."
		b = p.getBonusType(-1)
		return (p.isHills() and b not in self.FOOD) or b in self.MINE

	def moveOut(self):
		"Elephants (unless the capital sits on them), calendar and late resources leave the capital's fat cross."
		if not self.chance(P_MOVE_OUT[self.level]):
			return
		ring = []
		for p in self.around(self.cx, self.cy, 7):
			if not self.capitalBFC.has_key(self.key(p)) and self.pdist(p, self.capital) >= 3:
				ring.append(p)
		for p in self.capitalBFCPlots():
			b = p.getBonusType(-1)
			if b in self.MOVE_OUT:
				p.setBonusType(-1)
				moved = self.place([b], ring, "moved out", near=p, ignoreVariety=True)
				if moved is None:
					self.note("%s at %d,%d removed (no room outside the fat cross)" % (gc.getBonusInfo(b).getType(), p.getX(), p.getY()))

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

	def removeJungle(self):
		"""Never jungle in the capital's fat cross: forest where it may grow, else open land.
		A resource that lives only in jungle (gems, ...) moves out of the fat cross."""
		ring = None
		for p in self.fatCross(self.cx, self.cy):
			if p.getFeatureType() != self.JUNGLE or self.protected.has_key(self.key(p)):
				continue
			b = p.getBonusType(-1)
			t = p.getTerrainType()
			pt = p.getPlotType()
			if b != -1 and not self.bonusFits(b, p, t, pt, self.FOREST, True) and not self.bonusFits(b, p, t, pt, -1, True):
				if ring is None:
					ring = []
					for q in self.around(self.cx, self.cy, 6):
						if not self.capitalBFC.has_key(self.key(q)) and self.pdist(q, self.capital) >= 3:
							ring.append(q)
				p.setBonusType(-1)
				if self.place([b], ring, "moved out", near=p, ignoreVariety=True) is None:
					self.note("%s at %d,%d removed (it needs jungle)" % (gc.getBonusInfo(b).getType(), p.getX(), p.getY()))
				b = -1
			p.setFeatureType(-1, 0)
			centre = p.getX() == self.cx and p.getY() == self.cy
			if not centre and (b == -1 or self.bonusFits(b, p, t, pt, self.FOREST, True)) and p.canHaveFeature(self.FOREST):
				self.addForest(p)
				self.count("forests")
			self.count("jungle cleared")

	def clearSomeHills(self):
		"One or two capital hills without forest or jungle, so a worker can mine at once."
		plots = self.capitalBFCPlots()
		target = self.between(OPEN_HILLS[self.level])
		have = 0
		wooded = []
		for p in plots:
			if not p.isHills():
				continue
			f = p.getFeatureType()
			if f == -1:
				have += 1
			elif f == self.FOREST or f == self.JUNGLE:
				b = p.getBonusType(-1)
				# a mine resource first (gold, iron, copper, ...), then any other resource
				if b in self.MINE:
					rank = 0
				elif b != -1:
					rank = 1
				else:
					rank = 2
				wooded.append((rank, self.rand(10), p))
		wooded.sort()
		for rank, r, p in wooded:
			if have >= target:
				break
			b = p.getBonusType(-1)
			if b != -1 and not self.bonusFits(b, p, p.getTerrainType(), p.getPlotType(), -1, True):
				continue  # the resource needs its forest or jungle (fur, gems, ...)
			p.setFeatureType(-1, 0)
			have += 1
			self.count("hills cleared")

	def coverBareTiles(self):
		"No bare tile in the capital's fat cross: river grassland, or forest."
		plots = self.capitalBFCPlots()
		# flat plains without a resource (forested or not) become grassland
		for p in plots:
			if (p.getTerrainType() == self.PLAINS and p.isFlatlands() and p.getBonusType(-1) == -1
					and p.getFeatureType() != self.FLOOD_PLAINS and self.chance(P_GRASS_CAPITAL[self.level])):
				p.setTerrainType(self.GRASS, True, True)
				self.count("grassland")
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
				self.addForest(p)
				self.count("forests")

	def shapeSurroundings(self):
		"Further out: plains by rivers become grassland or flood plains, tundra gets snowy forest, some forest."
		plots = []
		for p in self.around(self.cx, self.cy, WIDE_RADIUS[self.level]):
			if self.capitalBFC.has_key(self.key(p)) or self.siteKeys.has_key(self.key(p)):
				continue
			if p.isWater() or p.isPeak() or not self.isFree(p):
				continue
			plots.append(p)
		for p in plots:
			t = p.getTerrainType()
			f = p.getFeatureType()
			if f == self.FOREST and (t == self.TUNDRA or t == self.SNOW):
				if p.getFeatureVariety() != FOREST_SNOWY:
					p.setFeatureType(self.FOREST, FOREST_SNOWY)
				continue
			if f != -1 or p.getBonusType(-1) != -1:
				continue
			if t == self.TUNDRA:
				if self.chance(P_TUNDRA_FOREST[self.level]) and p.canHaveFeature(self.FOREST):
					self.addForest(p)
					self.count("forests")
				continue
			if t == self.PLAINS and p.isFlatlands():
				river = self.hasRiverEdge(p)
				if river:
					percent = P_RIVER_PLAINS[self.level]
				else:
					percent = P_DRY_PLAINS[self.level]
				if not self.chance(percent):
					continue
				if river and self.chance(35) and self.floodPlainsFit(p):
					p.setTerrainType(self.DESERT, True, True)
					if p.canHaveFeature(self.FLOOD_PLAINS):
						p.setFeatureType(self.FLOOD_PLAINS, -1)
						self.count("flood plains")
						continue
					p.setTerrainType(self.PLAINS, True, True)
				p.setTerrainType(self.GRASS, True, True)
				self.count("grassland")
		# some more forest, in clumps, away from rivers
		for p in plots:
			if p.getFeatureType() != -1 or p.getBonusType(-1) != -1 or not self.isGrassOrPlains(p):
				continue
			if self.hasRiverEdge(p) or not p.canHaveFeature(self.FOREST):
				continue
			percent = P_FOREST_SPRINKLE[self.level]
			for q in self.around(p.getX(), p.getY(), 1):
				if q.getFeatureType() == self.FOREST:
					percent += 6
					break
			if self.chance(percent):
				self.addForest(p)
				self.count("forests")

	def floodPlainsFit(self, p):
		"Not where food or flood plains are already plenty."
		plenty = 0
		for q in self.around(p.getX(), p.getY(), 2):
			if q.getFeatureType() == self.FLOOD_PLAINS or q.getBonusType(-1) in self.FOOD:
				plenty += 1
		return plenty < 3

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
		"CvPlot::canHaveBonus for the plot as it would be after a change (river side allowed)."
		bi = gc.getBonusInfo(b)
		if plotType == PlotTypes.PLOT_PEAK or plotType == PlotTypes.PLOT_OCEAN:
			return False
		if feature != -1:
			if not bi.isFeature(feature) or not bi.isFeatureTerrain(terrain):
				return False
		elif b == self.GEMS and bi.isFeatureTerrain(terrain):
			pass  # gems keep well without their jungle (the game itself clears it near starts)
		elif not bi.isTerrain(terrain):
			return False
		if plotType == PlotTypes.PLOT_HILLS:
			if not bi.isHills():
				return False
		elif not bi.isFlatlands():
			return False
		# bNoRiverSide is left out on purpose: it only keeps the map generator from putting
		# corn, rice, cows, iron, ... by rivers. In play they work there as anywhere, and the
		# World Builder places them so too.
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

	def sectorCounts(self):
		"Land resources in each direction from the capital, outside its fat cross."
		counts = {}
		for p in self.around(self.cx, self.cy, 7):
			if p.isWater() or p.getBonusType(-1) == -1 or self.capitalBFC.has_key(self.key(p)):
				continue
			o = self.octant(p)
			counts[o] = counts.get(o, 0) + 1
		return counts

	def place(self, kinds, plots, what, mustHill=False, near=None, changeHills=True, flatOnly=False,
			ignoreVariety=False, spread=False, wet=False):
		"Puts one resource of the given kinds on the plot that needs the fewest changes."
		if near is None:
			near = self.capital
		counts = self.bonusCounts()
		allowed = []
		for b in kinds:
			if ignoreVariety or counts.get(b, 0) < MAX_SAME_BONUS:
				allowed.append(b)
		sectors = {}
		if spread:
			sectors = self.sectorCounts()
		dryRice = self.chance(P_DRY_RICE)
		best = None
		for p in plots:
			if p.getBonusType(-1) != -1 or p.isPeak() or p.isWater():
				continue
			if flatOnly and p.isHills():
				continue
			if wet and not p.isFreshWater():
				continue
			if self.siteKeys.has_key(self.key(p)) or not self.isFree(p):
				continue
			for cost, t, pt, f in self.variants(p, mustHill, changeHills):
				for b in allowed:
					if b == self.RICE and not dryRice and not p.isFreshWater():
						continue
					fits = self.bonusFits(b, p, t, pt, f, False)
					penalty = 0
					if not fits and self.level >= LEVEL_STRONG:
						fits = self.bonusFits(b, p, t, pt, f, True)
						penalty = 4
					if not fits:
						continue
					# variety: a kind already around costs more
					score = cost * 10 + penalty + self.pdist(p, near) + self.rand(8)
					if not ignoreVariety:
						score += 12 * counts.get(b, 0)
					if spread:
						score += 5 * sectors.get(self.octant(p), 0)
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
			if f == self.FOREST:
				self.addForest(p)
			elif f == -1:
				p.setFeatureType(-1, 0)
			else:
				p.setFeatureType(f, -1)
		if p.getBonusType(-1) == -1 and self.bonusFits(b, p, p.getTerrainType(), p.getPlotType(), p.getFeatureType(), True):
			p.setBonusType(b)
			self.count(what)
			self.note("%s: %s at %d,%d" % (what, gc.getBonusInfo(b).getType(), p.getX(), p.getY()))
			return p
		self.note("%s did not fit at %d,%d" % (gc.getBonusInfo(b).getType(), p.getX(), p.getY()))
		return None

	def foodRank(self, p):
		"0 a wet grain, 1 an animal, 2 a dry grain, 3 any other food (deer, ...)."
		b = p.getBonusType(-1)
		if b in self.GRAIN:
			if p.isFreshWater():
				return 0
			return 2
		if b in self.ANIMAL:
			return 1
		return 3

	def trimCapitalFood(self):
		"Two food tiles in the capital: the best grain and the best animal stay; a second grain or animal leaves."
		if self.level < LEVEL_NORMAL:
			return
		food = []
		for p in self.capitalBFCPlots():
			if p.getBonusType(-1) in self.LAND_FOOD:
				food.append((self.foodRank(p), self.rand(10), p))
		food.sort()
		keep = []
		grain = False
		animal = False
		for rank, r, p in food:
			if len(keep) >= CAPITAL_FOOD_MAX:
				break
			b = p.getBonusType(-1)
			if b in self.GRAIN:
				if grain:
					continue
				grain = True
			elif b in self.ANIMAL:
				if animal:
					continue
				animal = True
			keep.append(self.key(p))
		if len(keep) == len(food):
			return
		ring = []
		for q in self.around(self.cx, self.cy, 6):
			if not self.capitalBFC.has_key(self.key(q)) and self.pdist(q, self.capital) >= 3:
				ring.append(q)
		for rank, r, p in food:
			if self.key(p) in keep:
				continue
			b = p.getBonusType(-1)
			p.setBonusType(-1)
			if self.place([b], ring, "moved out", near=p, ignoreVariety=True, changeHills=False) is None:
				self.note("%s at %d,%d removed (too much food in the capital)" % (gc.getBonusInfo(b).getType(), p.getX(), p.getY()))

	def placeCapitalFood(self):
		"A wet grain and an animal in the capital's fat cross; with wheat, two flood plains."
		plots = self.capitalBFCPlots()
		self.trimCapitalFood()
		grains = []
		animals = 0
		for p in plots:
			b = p.getBonusType(-1)
			if b in self.GRAIN:
				grains.append(p)
			elif b in self.ANIMAL:
				animals += 1
		wetGrain = None
		for p in grains:
			if p.isFreshWater():
				wetGrain = p
		if wetGrain is None and self.chance(P_CAPITAL_GRAIN[self.level]):
			if grains:
				# a dry grain moves to the water (and back if there is no room there)
				old = grains[0]
				b = old.getBonusType(-1)
				old.setBonusType(-1)
				wetGrain = self.place([b] + self.GRAIN, plots, "food", changeHills=False, wet=True, ignoreVariety=True)
				if wetGrain is None:
					old.setBonusType(b)
					wetGrain = old
				else:
					self.count("food", -1)
					self.count("grain watered")
			else:
				wetGrain = self.place(self.shuffled(self.GRAIN), plots, "food", changeHills=False, wet=True)
		if animals == 0 and self.chance(P_CAPITAL_ANIMAL[self.level]):
			self.place(self.shuffled(self.ANIMAL), plots, "food", changeHills=False)
		if wetGrain is not None and wetGrain.getBonusType(-1) == self.WHEAT:
			self.addFloodPlains(plots, WHEAT_FLOOD_PLAINS)
		self.trimCapitalFood()

	def addFloodPlains(self, plots, wanted):
		have = 0
		candidates = []
		for p in plots:
			if p.getFeatureType() == self.FLOOD_PLAINS:
				have += 1
			elif (p.isFlatlands() and self.hasRiverEdge(p) and p.getFeatureType() == -1 and p.getBonusType(-1) == -1
					and self.isGrassOrPlains(p)):
				candidates.append(p)
		for p in self.shuffled(candidates):
			if have >= wanted:
				break
			old = p.getTerrainType()
			p.setTerrainType(self.DESERT, True, True)
			if p.canHaveFeature(self.FLOOD_PLAINS):
				p.setFeatureType(self.FLOOD_PLAINS, 0)
				have += 1
				self.count("flood plains")
			else:
				p.setTerrainType(old, True, True)

	def gemsAllowed(self):
		"Gems are rare: only near the equator or where the map already has gems close by."
		if self.GEMS < 0:
			return False
		if self.capital.getLatitude() <= GEMS_LATITUDE:
			return True
		for p in self.around(self.cx, self.cy, GEMS_NEAR):
			if p.getBonusType(-1) == self.GEMS:
				return True
		return False

	def placeCapitalMine(self):
		"Now and then one of the capital's mining hills carries gold, silver, copper or iron (rarely gems)."
		if not self.chance(P_CAPITAL_MINE_RESOURCE[self.level]):
			return
		if self.countIn(self.capitalBFCPlots(), self.MINE) > 0:
			return
		kinds = self.shuffled(self.CAPITAL_MINE)
		if self.gemsAllowed() and self.chance(P_GEMS):
			kinds = [self.GEMS] + kinds
		hills = []
		for p in self.capitalBFCPlots():
			if p.isHills() and p.getBonusType(-1) == -1:
				hills.append(p)
		self.place(kinds, hills, "resources", mustHill=True, changeHills=False)

	def placeSeafood(self, water):
		counts = self.bonusCounts()
		best = None
		for p in water:
			if p.getBonusType(-1) != -1:
				continue
			for b in self.SEAFOOD:
				if counts.get(b, 0) >= MAX_SAME_BONUS + 1:
					continue
				penalty = 0
				if not p.canHaveBonus(b, False):
					if self.level < LEVEL_STRONG or not p.canHaveBonus(b, True):
						continue
					penalty = 4
				score = penalty + 6 * counts.get(b, 0) + self.rand(8)
				if p.isAdjacentToLand():
					score -= 3  # workable from the coast tiles that matter most
				if best is None or score < best[0]:
					best = (score, p, b)
		if best is None:
			self.note("no water for seafood")
			return None
		score, p, b = best
		p.setBonusType(b)
		self.count("seafood")
		self.note("seafood: %s at %d,%d" % (gc.getBonusInfo(b).getType(), p.getX(), p.getY()))
		return p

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
				c = self.capital
				if c.getBonusType(-1) == -1 and self.bonusFits(b, c, c.getTerrainType(), c.getPlotType(), c.getFeatureType(),
						self.level >= LEVEL_STRONG):
					self.capital.setBonusType(b)
					self.count("resources")
					self.note("capital on %s" % gc.getBonusInfo(b).getType())
					break

		# food for cities 2 to 6. A coastal city 2 is the high-food (National Epic) site, with
		# seafood; without one, one of cities 2 and 3 gets extra food on land.
		gpSite = 1 + self.rand(2)
		if self.seaSite is not None:
			gpSite = -1
			water = self.seaWaterPlots(self.seaSite)
			target = 2
			if self.level >= LEVEL_STRONG and self.chance(50):
				target = 3
			have = self.countIn(self.fatCross(self.seaSite.getX(), self.seaSite.getY()), self.SEAFOOD)
			while have < target:
				if self.chance(pGoal + 10):
					self.placeSeafood(water)
				have += 1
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
			if s is self.seaSite:
				target = 1  # plus its seafood
				have = self.countIn(plots, self.LAND_FOOD)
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
		if self.countIn(self.around(self.cx, self.cy, 4), self.COPPER_HORSE) == 0 and self.chance(P_COPPER_HORSE[self.level]):
			self.place(self.shuffled(self.COPPER_HORSE)[:1] + self.COPPER_HORSE, near4, "resources", spread=True)
		# iron close
		if self.countIn(self.around(self.cx, self.cy, 6), self.IRON) == 0 and self.chance(P_IRON[self.level]):
			self.place(self.IRON, near5, "resources", spread=True)
		# one or two early happiness resources
		target = 1
		if self.chance(35 + 10 * self.level):
			target = 2
		have = self.countIn(self.around(self.cx, self.cy, 4), self.HAPPY)
		while have < target:
			if self.chance(pGoal):
				happy = self.shuffled(self.HAPPY)
				if self.GEMS in happy and not (self.gemsAllowed() and self.chance(P_GEMS)):
					happy.remove(self.GEMS)
				self.place(happy, near4, "resources", spread=True)
			have += 1
		# stone or marble on a hill
		haveStone = False
		for p in self.around(self.cx, self.cy, 4):
			if p.getBonusType(-1) in self.STONE_MARBLE and p.isHills():
				haveStone = True
		if not haveStone and self.chance(P_STONE_MARBLE[self.level]):
			self.place(self.shuffled(self.STONE_MARBLE), near4, "resources", True, spread=True)

	## units, sight and the map

	def moveUnits(self):
		"""The settler to the capital site; the other starting units to random plots near it,
		never on the settler's own tile (as the game scatters a human's starting units)."""
		self.settler = None
		moved = self.cx != self.ox or self.cy != self.oy
		before = []
		if moved:
			for p in self.around(self.ox, self.oy, 6):
				if p.isRevealed(self.team, False):
					before.append(p)
		settlers = []
		others = []
		unit, it = self.player.firstUnit(False)
		while unit:
			# (the game scatters a human's other starting units over the start's fat cross)
			if not unit.isDead() and self.dist(unit.getX(), unit.getY(), self.ox, self.oy) <= 2:
				if unit.isFound():
					settlers.append(unit)
				else:
					others.append(unit)
			unit, it = self.player.nextUnit(it, False)
		if settlers:
			self.settler = settlers[0]
		if moved:
			for unit in settlers:
				unit.setXY(self.cx, self.cy, False, True, True)
			sx, sy = self.cx, self.cy
		elif self.settler is not None:
			sx, sy = self.settler.getX(), self.settler.getY()
		else:
			sx, sy = self.ox, self.oy
		for unit in others:
			if not moved and (unit.getX() != sx or unit.getY() != sy):
				continue  # the game already put it apart from the settler
			spot = self.escortSpot(sx, sy)
			if spot is not None:
				unit.setXY(spot.getX(), spot.getY(), False, True, True)
				self.note("%s at %d,%d, apart from the settler" % (unit.getName(), spot.getX(), spot.getY()))
			elif moved:
				unit.setXY(sx, sy, False, True, True)
		if not moved:
			return
		self.player.setStartingPlot(self.capital, True)
		for p in self.around(self.cx, self.cy, 2):
			p.setRevealed(self.team, True, False, -1)
		for p in before:
			if not p.isVisible(self.team, False) and self.pdist(p, self.capital) > 2:
				p.setRevealed(self.team, False, False, -1)

	def escortSpot(self, sx, sy):
		"A random plot of the settler's fat cross, not its own tile, where a unit may stand."
		home = self.plot(sx, sy)
		candidates = []
		for p in self.fatCross(sx, sy):
			if p.getX() == sx and p.getY() == sy:
				continue
			if p.isWater() or p.isPeak() or p.isImpassable() or p.getArea() != home.getArea():
				continue
			if not self.isFree(p):
				continue
			candidates.append(p)
		if not candidates:
			return None
		return candidates[self.rand(len(candidates))]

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
		# (the game picked its suggested city places, the blue circles, before the land changed
		# and the start moved: they would stay on plots that are now unseen)
		self.player.AI_updateFoundValues(False)
		CyInterface().setDirty(InterfaceDirtyBits.ColoredPlots_DIRTY_BIT, True)
		CyInterface().setDirty(InterfaceDirtyBits.GlobeLayer_DIRTY_BIT, True)
		CyInterface().setDirty(InterfaceDirtyBits.MinimapSection_DIRTY_BIT, True)
		CyInterface().setDirty(InterfaceDirtyBits.SelectionButtons_DIRTY_BIT, True)
		self.note("done: " + self.summary())
