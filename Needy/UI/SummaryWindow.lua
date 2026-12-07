-- The end-of-run report (an Awards page and a Stats page). A small window that grows to fit what it shows:
-- one compact card per award, yours edged in gold.
local _, ns = ...

local SummaryWindow = {}
ns.SummaryWindow = SummaryWindow

local W = ns.Widgets
local GOLD = W.GOLD

local WIDTH = 430
local CONTENT_WIDTH = WIDTH - 36 -- inside the inset, clear of the scroll thumb
local TOP = 66 -- title bar and heading, above the inset
local BOTTOM = 32 -- the buttons, below it
local PAD = 6 -- inside the inset
local MIN_HEIGHT, MAX_HEIGHT = 190, 470
local CARD_HEIGHT = 46
local CARD_GAP = 4
local ICON_SIZE = 30
local EMPTY_HEIGHT = 60
local WHITE = "Interface\\Buttons\\WHITE8x8"

local TABS = {
	{ "awards", "Awards" },
	{ "stats", "Stats" },
}

local win
local cards = {}
local current

-- Award cards ---------------------------------------------------------------------------------------

local function createCard(parent)
	local card = CreateFrame("Frame", nil, parent, "BackdropTemplate")
	card:SetHeight(CARD_HEIGHT)
	card:SetBackdrop(W.FLAT_BACKDROP)
	card:SetBackdropColor(0.07, 0.07, 0.08, 0.92)

	-- A gold strip down the left edge, fading across the card.
	card.wash = card:CreateTexture(nil, "BACKGROUND", nil, 1)
	card.wash:SetTexture(WHITE)
	card.wash:SetPoint("TOPLEFT", 1, -1)
	card.wash:SetPoint("BOTTOMLEFT", 1, 1)
	card.wash:SetWidth(CONTENT_WIDTH * 0.55)
	card.strip = card:CreateTexture(nil, "BORDER")
	card.strip:SetPoint("TOPLEFT", 1, -1)
	card.strip:SetPoint("BOTTOMLEFT", 1, 1)
	card.strip:SetWidth(3)

	card.iconFrame = CreateFrame("Frame", nil, card)
	card.iconFrame:SetSize(ICON_SIZE, ICON_SIZE)
	card.iconFrame:SetPoint("LEFT", 11, 0)
	card.icon = card.iconFrame:CreateTexture(nil, "ARTWORK")
	card.icon:SetAllPoints()
	ns.CropIcon(card.icon)
	card.border = card.iconFrame:CreateTexture(nil, "OVERLAY")
	card.border:SetAllPoints()
	card.border:SetTexture("Interface\\Common\\WhiteIconFrame")

	card.title = W.Text(card, "GameFontNormal")
	card.title:SetPoint("TOPLEFT", card.iconFrame, "TOPRIGHT", 10, -1)
	card.title:SetWordWrap(false)
	card.text = W.Text(card, "GameFontHighlightSmall")
	card.text:SetPoint("BOTTOMLEFT", card.iconFrame, "BOTTOMRIGHT", 10, 1)
	card.text:SetTextColor(0.7, 0.7, 0.7)
	card.text:SetWordWrap(false)

	card.players = W.Text(card, "GameFontHighlight")
	card.players:SetPoint("RIGHT", -10, 0)
	card.players:SetJustifyH("RIGHT")
	card.players:SetWordWrap(true)
	card.players:SetMaxLines(2)

	card.appear = card:CreateAnimationGroup()
	if card.appear.SetToFinalAlpha then card.appear:SetToFinalAlpha(true) end
	card.appearAlpha = card.appear:CreateAnimation("Alpha")
	card.appearAlpha:SetFromAlpha(0)
	card.appearAlpha:SetToAlpha(1)
	card.appearAlpha:SetDuration(0.25)
	return card
end

local function setCard(card, award, i, animate)
	local mine = false
	local names = {}
	for _, p in ipairs(award.players) do
		mine = mine or p.isSelf == true
		table.insert(names, ns.ColorName(p.name, p.class))
	end
	card.mine = mine
	card.icon:SetTexture(award.icon or ns.FALLBACK_ICON)
	card.border:SetVertexColor(GOLD[1], GOLD[2], GOLD[3])
	card.title:SetTextColor(GOLD[1], GOLD[2], GOLD[3])
	card.strip:SetColorTexture(GOLD[1], GOLD[2], GOLD[3], mine and 1 or 0.7)
	local a = mine and 0.2 or 0.1
	if card.wash.SetGradient and CreateColor then
		card.wash:SetGradient("HORIZONTAL", CreateColor(GOLD[1], GOLD[2], GOLD[3], a), CreateColor(GOLD[1], GOLD[2], GOLD[3], 0))
	else
		card.wash:SetColorTexture(GOLD[1], GOLD[2], GOLD[3], a / 2)
	end
	if mine then
		card:SetBackdropBorderColor(GOLD[1], GOLD[2], GOLD[3], 0.8)
	else
		card:SetBackdropBorderColor(1, 1, 1, 0.08)
	end

	card.title:SetText(award.title)
	card.text:SetText(award.text)
	card.players:SetText(table.concat(names, ", "))
	local playersWidth = math.floor(CONTENT_WIDTH * 0.36)
	card.players:SetWidth(playersWidth)
	local textWidth = CONTENT_WIDTH - 11 - ICON_SIZE - 10 - playersWidth - 16
	card.title:SetWidth(textWidth)
	card.text:SetWidth(textWidth)

	card.appear:Stop() -- hiding the page mid-animation would otherwise leave the card invisible
	if animate and ns.settings.animations then
		card.appearAlpha:SetStartDelay((i - 1) * 0.06)
		card:SetAlpha(0)
		card.appear:SetScript("OnFinished", function() card:SetAlpha(1) end)
		card.appear:Play()
	else
		card:SetAlpha(1)
	end
end

-- Pages -----------------------------------------------------------------------------------------------

local function createAwardsPage(parent)
	local page = CreateFrame("Frame", nil, parent)
	page:SetAllPoints()

	page.scroll, page.list = W.ScrollArea(page)
	page.scroll:SetPoint("TOPLEFT", PAD, -PAD)
	page.scroll:SetPoint("BOTTOMRIGHT", -14, PAD)

	page.empty = W.Text(page, "GameFontDisable")
	page.empty:SetPoint("CENTER", 0, 0)
	page.empty:SetText("Nothing stood out this run.")
	return page
end

-- The window grows or shrinks to fit the page, keeping its top edge where it is.
local function fit(contentHeight)
	local h = math.max(MIN_HEIGHT, math.min(MAX_HEIGHT, TOP + 2 * PAD + contentHeight + BOTTOM))
	win:SetHeight(h)
end

local function refreshHeader()
	local session = win.session
	local totals, stats = ns.Titles.Totals(session)
	local players = 0
	for _ in pairs(stats) do players = players + 1 end
	local mins = math.max(1, math.floor(((session.endTime or time()) - session.startTime) / 60 + 0.5))
	win.heading:SetText(ns.HistoryWindow.SessionLabel(session))
	win.sub:SetText(("%d items  |c%s·|r  %d players  |c%s·|r  %d min%s"):format(totals.items, W.FAINT_HEX, players,
		W.FAINT_HEX, mins, session.isTest and ("  |c%s·|r  |cffff9933test run|r"):format(W.FAINT_HEX) or ""))
end

local function refreshAwards(animate)
	local page = win.awardsPage
	local awards = ns.Titles.Compute(win.session)
	for _, card in ipairs(cards) do card:Hide() end
	local y = 0
	for i, a in ipairs(awards) do
		local card = cards[i]
		if not card then
			card = createCard(page.list)
			cards[i] = card
		end
		card:ClearAllPoints()
		card:SetPoint("TOPLEFT", 0, -y)
		card:SetPoint("RIGHT", page.list, "RIGHT", 0, 0)
		setCard(card, a, i, animate)
		card:Show()
		y = y + CARD_HEIGHT + CARD_GAP
	end
	local height = #awards > 0 and y - CARD_GAP or EMPTY_HEIGHT
	page.list:SetHeight(math.max(1, height))
	page.empty:SetShown(#awards == 0)
	fit(height)
	page.scroll.UpdateThumb()
end

-- animate: only when the report opens, not on every switch back to the Awards tab.
local function selectPage(key, animate)
	current = key
	win:SelectTab(key)
	win.awardsPage:SetShown(key == "awards")
	win.statsPage:SetShown(key == "stats")
	refreshHeader()
	if key == "awards" then
		refreshAwards(animate)
	else
		win.statsPage:SetSession(win.session)
		fit(win.statsPage:ContentHeight())
	end
end

local function create()
	win = W.Window("NeedySummary", "Needy - Run Report", WIDTH, MIN_HEIGHT)
	win:SetPoint("TOP", UIParent, "CENTER", 260, 220)

	win.heading = W.Text(win, "GameFontNormalLarge")
	win.heading:SetPoint("TOPLEFT", 62, -30)
	win.heading:SetPoint("RIGHT", win, "RIGHT", -12, 0)
	win.heading:SetWordWrap(false)
	win.sub = W.Text(win, "GameFontHighlightSmall")
	win.sub:SetPoint("TOPLEFT", win.heading, "BOTTOMLEFT", 0, -4)
	win.sub:SetTextColor(0.75, 0.75, 0.75)

	local inset = W.Inset(win)
	inset:SetPoint("TOPLEFT", 8, -TOP)
	inset:SetPoint("BOTTOMRIGHT", -8, BOTTOM)

	win.awardsPage = createAwardsPage(inset)
	win.statsPage = ns.StatsPage.Create(inset, CONTENT_WIDTH)

	win.close = W.Button(win, CLOSE or "Close", 76, 22)
	win.close:SetPoint("BOTTOMRIGHT", -8, 6)
	win.close:SetScript("OnClick", function() win:Hide() end)
	win.history = W.Button(win, "History", 76, 22)
	win.history:SetPoint("RIGHT", win.close, "LEFT", -2, 0)
	win.history:SetScript("OnClick", function() ns.HistoryWindow.Show(win.session) end)

	W.Tabs(win, "NeedySummary", TABS, selectPage)

	-- Keep the stats current when they're open during a run.
	ns.Listen("DROP_UPDATE", function()
		if win:IsShown() and current == "stats" and not win.session.endTime then
			refreshHeader()
			win.statsPage:SetSession(win.session)
			fit(win.statsPage:ContentHeight())
		end
	end)
end

function SummaryWindow.Show(session)
	if not session then
		ns.Print("No run to report on yet.")
		return
	end
	if not win then create() end
	win.session = session
	win:Show()
	win:Raise()
	win.awardsPage.scroll:SetVerticalScroll(0)
	win.statsPage.scroll:SetVerticalScroll(0)
	selectPage("awards", true)
end
