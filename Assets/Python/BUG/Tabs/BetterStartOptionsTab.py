## BetterStartOptionsTab
##
## Tab for the BetterStart options.

import BugOptionsTab

class BetterStartOptionsTab(BugOptionsTab.BugOptionsTab):
	"BetterStart Options Screen Tab"

	def __init__(self, screen):
		BugOptionsTab.BugOptionsTab.__init__(self, "BetterStart", "Better Start")

	def create(self, screen):
		tab = self.createTab(screen)
		panel = self.createMainPanel(screen)
		column = self.addOneColumnLayout(screen, panel)

		self.addLabel(screen, column, "BetterStart", "Better Start:")
		self.addCheckbox(screen, column, "BetterStart__Enabled")
		self.addCheckbox(screen, column, "BetterStart__AskAtStart")
		left, right = self.addTwoColumnLayout(screen, column, "BetterStartLevel")
		self.addTextDropdown(screen, left, right, "BetterStart__Level")
		screen.attachHSeparator(column, column + "Sep1")
		self.addLabel(screen, column, "BetterStartShortcut",
			"Alt+Ctrl+B asks again on the first turn, before the capital is founded.")
