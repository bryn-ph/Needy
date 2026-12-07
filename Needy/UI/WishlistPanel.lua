-- The Wishlist tab of settings: who wants what, and where it drops. Four views, as tabs along the top:
--   Mine       your items, where each drops and who else wants it
--   Overlaps   your items someone else wants too: your group's first (contested, orange), then guild (gold)
--   Everyone   everything your group and guildmates want, with who; the heart adds one to your list
--   People     everyone with a list, how many items and how many of yours; click one for just their list
-- Above the list: a search (item, dungeon, boss or person), a dungeon filter and the sort. Sorted by
-- dungeon, the list splits into a section per dungeon, which folds away on a click. Your group's lists
-- always count; "Include guildmates" adds your guild's, here and in DungeonJournal (the wantsFrom setting).
--
-- Each item row is a dark card washed with the item's quality colour from the left, with a strip of it down
-- the edge; contested and shared items get a coloured edge and a tag saying how many others want them.
local _, ns = ...

local WishlistPanel = {}
ns.WishlistPanel = WishlistPanel

local W = ns.Widgets

local ROW_HEIGHT = 54
local PERSON_HEIGHT = 40
local SECTION_HEIGHT = 24
local ROW_GAP = 4
local ICON_SIZE = 34
local BUTTON_SIZE = 22
local TEXT_LEFT = 10 + ICON_SIZE + 10
local TOOLBAR = 28 -- the view tabs, and the guild tick box beside them
local FILTERS = 34 -- the search, dungeon and sort, across the top of the inset
local INSET_PAD = 5
local SEARCH_WIDTH = 180
local DUNGEON_WIDTH = 170
local SORT_WIDTH = 120
local WHITE = "Interface\\Buttons\\WHITE8x8"
local OTHER = "Other" -- the section for items DungeonJournal doesn't list

local VIEWS = { { "mine", "Mine" }, { "overlaps", "Overlaps" }, { "everyone", "Everyone" }, { "people", "People" } }
local SORTS = { { "dungeon", "By dungeon" }, { "wanted", "Most wanted" }, { "name", "By name" } }
local DEFAULT_SORT = { mine = "dungeon", overlaps = "wanted", everyone = "wanted" }

local function nobodyText()
	return ns.settings.wantsFrom == "group" and "Nobody else in your group wants this"
		or "Nobody else in your group or guild wants this"
end

local function plural(n, one, many)
	return ("%d %s"):format(n, n == 1 and one or many)
end

-- Data ------------------------------------------------------------------------------------------------

-- Everything a row needs about one item.
local function itemEntry(id, name)
	local source = ns.DungeonJournal.Source(id)
	name = name or (source and source.name)
	if not name and C_Item and C_Item.GetItemNameByID then
		local known = C_Item.GetItemNameByID(id)
		if type(known) == "string" then name = known end
	end
	return { id = id, name = name, source = source, who = ns.Sharing.WhoWants(id), mine = ns.Wishlist.Has(id) }
end

local function dungeonOf(e)
	return e.source and e.source.dungeon or OTHER
end

local function wantedBy(who, name)
	for _, key in ipairs({ "group", "guild" }) do
		for _, p in ipairs(who[key]) do
			if p.name == name then return true end
		end
	end
	return false
end

-- The items behind a view, before the search and dungeon filters. person: Everyone narrowed to one list.
local function collect(view, person)
	local out = {}
	if view == "mine" or view == "overlaps" then
		for _, item in ipairs(ns.Wishlist.List()) do
			local e = itemEntry(item.id, item.name)
			if view == "mine" or e.who.count > 0 then table.insert(out, e) end
		end
	elseif view == "everyone" then
		for _, w in ipairs(ns.Sharing.Wanted()) do
			if not person or wantedBy(w, person) then table.insert(out, itemEntry(w.id)) end
		end
	end
	return out
end

local function has(text, query)
	return type(text) == "string" and text:lower():find(query, 1, true) ~= nil
end

local function matches(e, query)
	if query == "" then return true end
	if has(e.name, query) or (e.source and (has(e.source.dungeon, query) or has(e.source.boss, query))) then
		return true
	end
	for _, key in ipairs({ "group", "guild" }) do
		for _, p in ipairs(e.who[key]) do
			if has(p.name, query) then return true end
		end
	end
	return false
end

local function byName(a, b)
	local an, bn = a.name or "", b.name or ""
	if an ~= bn then return an < bn end
	return a.id < b.id
end

local SORTERS = {
	name = byName,
	-- Most wanted in your group, then most wanted at all.
	wanted = function(a, b)
		if #a.who.group ~= #b.who.group then return #a.who.group > #b.who.group end
		if a.who.count ~= b.who.count then return a.who.count > b.who.count end
		return byName(a, b)
	end,
	-- DungeonJournal's order of dungeons, then bosses; items it doesn't list go last.
	dungeon = function(a, b)
		local ao, bo = a.source and a.source.order or math.huge, b.source and b.source.order or math.huge
		if ao ~= bo then return ao < bo end
		local ad, bd = dungeonOf(a), dungeonOf(b)
		if ad ~= bd then return ad < bd end
		local ab, bb = a.source and a.source.bossIndex or 0, b.source and b.source.bossIndex or 0
		if ab ~= bb then return ab < bb end
		return byName(a, b)
	end,
}

-- The dungeons in a list of items, with how many each: { { name, count, order }, ... } in journal order.
local function dungeonsIn(items)
	local seen, out = {}, {}
	for _, e in ipairs(items) do
		local d = dungeonOf(e)
		if not seen[d] then
			seen[d] = { name = d, count = 0, order = e.source and e.source.order or math.huge }
			table.insert(out, seen[d])
		end
		seen[d].count = seen[d].count + 1
	end
	table.sort(out, function(a, b)
		if a.order ~= b.order then return a.order < b.order end
		return a.name < b.name
	end)
	return out
end

-- Everyone with a list, each with how many of their items pass the dungeon filter and how many of those
-- are on yours: group first, then most of yours, then most items.
local function peopleEntries(dungeon, query)
	local out = {}
	for _, p in ipairs(ns.Sharing.People()) do
		if query == "" or has(p.name, query) then
			local count, mine = 0, 0
			for id in pairs(p.items) do
				local source = ns.DungeonJournal.Source(id)
				local d = source and source.dungeon or OTHER
				if not dungeon or d == dungeon then
					count = count + 1
					if ns.Wishlist.Has(id) then mine = mine + 1 end
				end
			end
			if count > 0 then
				table.insert(out, { name = p.name, class = p.class, where = p.where, count = count, mine = mine })
			end
		end
	end
	table.sort(out, function(a, b)
		if a.where ~= b.where then return a.where == "group" end
		if a.mine ~= b.mine then return a.mine > b.mine end
		if a.count ~= b.count then return a.count > b.count end
		return a.name < b.name
	end)
	return out
end

-- Item rows ---------------------------------------------------------------------------------------------

-- A small coloured pill, for the tags on the right of a row.
local function createTag(row)
	local tag = CreateFrame("Frame", nil, row, "BackdropTemplate")
	tag:SetBackdrop(W.FLAT_BACKDROP)
	tag:SetHeight(15)
	tag.text = W.Text(tag, "GameFontHighlightSmall")
	tag.text:SetPoint("CENTER", 0, 0)
	tag:Hide()
	return tag
end

-- Shows the pill in colour c with text; returns its width.
local function setTag(tag, c, text)
	if not c then
		tag:Hide()
		return 0
	end
	tag:SetBackdropColor(c[1], c[2], c[3], 0.22)
	tag:SetBackdropBorderColor(c[1], c[2], c[3], 0.9)
	tag.text:SetTextColor(c[1], c[2], c[3])
	tag.text:SetText(text)
	local w = W.StringWidth(tag.text) + 12
	tag:SetWidth(w)
	tag:Show()
	return w
end

local function overlapTag(row, overlap, who)
	if overlap == "contested" then
		return setTag(row.tag, W.CONTESTED, ("%d in your group"):format(#who.group))
	elseif overlap == "shared" then
		return setTag(row.tag, ns.Wishlist.RIM, ("%d in your guild"):format(#who.guild))
	end
	return setTag(row.tag, nil)
end

-- The edge says how the item overlaps; the strip and wash say its quality.
local function paint(row, quality, overlap)
	local r, g, b = ns.QualityColor(quality)
	row.strip:SetColorTexture(r, g, b, 0.9)
	if row.wash.SetGradient and CreateColor then
		row.wash:SetGradient("HORIZONTAL", CreateColor(r, g, b, 0.16), CreateColor(r, g, b, 0))
	else
		row.wash:SetColorTexture(r, g, b, 0.08)
	end
	if overlap == "contested" then
		local c = W.CONTESTED
		row:SetBackdropBorderColor(c[1], c[2], c[3], 0.85)
	elseif overlap == "shared" then
		local c = ns.Wishlist.RIM
		row:SetBackdropBorderColor(c[1], c[2], c[3], 0.55)
	else
		row:SetBackdropBorderColor(1, 1, 1, 0.08)
	end
end

local function setHover(row, on)
	row.hover:SetShown(on)
	if row.remove then
		row.remove:SetAlpha(on and 1 or 0.55)
		row.toggle:SetAlpha(on and 1 or (ns.Wishlist.Has(row.itemID) and 0.9 or 0.45))
	end
end

-- The dark card every row sits on, with a strip down its left edge and a hover highlight.
local function createCard(parent, width, height, kind)
	local row = CreateFrame(kind or "Frame", nil, parent, "BackdropTemplate")
	row:SetSize(width, height)
	row:SetBackdrop(W.FLAT_BACKDROP)
	row:SetBackdropColor(0.07, 0.07, 0.08, 0.92)
	row:SetBackdropBorderColor(1, 1, 1, 0.08)
	row:EnableMouse(true)
	row.wash = row:CreateTexture(nil, "BACKGROUND", nil, 1)
	row.wash:SetTexture(WHITE)
	row.wash:SetPoint("TOPLEFT", 1, -1)
	row.wash:SetPoint("BOTTOMLEFT", 1, 1)
	row.wash:SetWidth(width * 0.6)
	row.strip = row:CreateTexture(nil, "BORDER")
	row.strip:SetPoint("TOPLEFT", 1, -1)
	row.strip:SetPoint("BOTTOMLEFT", 1, 1)
	row.strip:SetWidth(3)
	row.hover = row:CreateTexture(nil, "BACKGROUND", nil, 2)
	row.hover:SetAllPoints()
	row.hover:SetColorTexture(1, 1, 1, 0.05)
	row.hover:Hide()
	return row
end

local function createRow(parent, width)
	local row = createCard(parent, width, ROW_HEIGHT)

	row.icon = W.ItemIcon(row, ICON_SIZE)
	row.icon:SetPoint("LEFT", 10, 0)
	row.icon:EnableMouse(false)

	row.textWidth = width - TEXT_LEFT - BUTTON_SIZE - 16
	row.name = W.Text(row, "GameFontNormal")
	row.name:SetPoint("TOPLEFT", TEXT_LEFT, -7)
	row.name:SetWordWrap(false)
	row.where = W.Text(row, "GameFontHighlightSmall")
	row.where:SetPoint("TOPLEFT", row.name, "BOTTOMLEFT", 0, -3)
	row.where:SetWidth(row.textWidth)
	row.where:SetTextColor(0.6, 0.6, 0.6)
	row.where:SetWordWrap(false)
	row.wanters = W.Text(row, "GameFontHighlightSmall")
	row.wanters:SetPoint("TOPLEFT", row.where, "BOTTOMLEFT", 0, -3)
	row.wanters:SetWidth(row.textWidth)
	row.wanters:SetWordWrap(false)

	row.tag = createTag(row)
	row.tag:SetPoint("TOPRIGHT", -(BUTTON_SIZE + 14), -6)

	-- Your items: take it off. Everyone's: the heart, lit when it's on your list, to add or remove it.
	row.remove = CreateFrame("Button", nil, row, "UIPanelCloseButton")
	row.remove:SetSize(BUTTON_SIZE, BUTTON_SIZE)
	row.remove:ClearAllPoints()
	row.remove:SetPoint("RIGHT", -8, 0)
	row.remove:SetScript("OnClick", function()
		GameTooltip:Hide()
		ns.Wishlist.Toggle(row.itemID)
	end)
	row.remove:SetScript("OnEnter", function() setHover(row, true) end)
	row.remove:SetScript("OnLeave", function()
		setHover(row, false)
		GameTooltip:Hide()
	end)

	row.toggle = CreateFrame("Button", nil, row)
	row.toggle:SetSize(BUTTON_SIZE, BUTTON_SIZE)
	row.toggle:SetPoint("RIGHT", -8, 0)
	row.toggle.mark = row.toggle:CreateTexture(nil, "ARTWORK")
	row.toggle.mark:SetTexture(ns.Wishlist.MARK)
	row.toggle.mark:SetSize(18, 18)
	row.toggle.mark:SetPoint("CENTER")
	row.toggle:SetScript("OnClick", function()
		GameTooltip:Hide()
		ns.Wishlist.Toggle(row.itemID, row.itemName)
	end)
	row.toggle:SetScript("OnEnter", function(self)
		setHover(row, true)
		W.Tip(self, ns.Wishlist.Has(row.itemID) and "Remove from wishlist" or "Add to wishlist")
	end)
	row.toggle:SetScript("OnLeave", function()
		setHover(row, false)
		GameTooltip:Hide()
	end)

	row:SetScript("OnEnter", function(self)
		setHover(self, true)
		if not self.link then return end
		W.ItemTooltip(self, self.link)
		if self.who then
			W.AddWanters(GameTooltip, self.who, ns.Wishlist.Has(self.itemID))
			GameTooltip:Show()
		end
	end)
	row:SetScript("OnLeave", function(self)
		setHover(self, false)
		GameTooltip:Hide()
	end)
	row:SetScript("OnMouseUp", function(self)
		if self.link and IsModifiedClick and IsModifiedClick() and HandleModifiedItemClick then
			HandleModifiedItemClick(self.link)
		end
	end)
	return row
end

-- Shows what's known straight away, then fills in the game's name and link once the item has loaded.
-- grouped: the list has dungeon sections, so the row only names the boss.
local function setRow(row, entry, view, grouped)
	local id, source = entry.id, entry.source
	row.itemID = id
	row.who = entry.who
	row.link = "item:" .. id
	row.itemName = entry.name
	local quality = source and source.quality or W.DropQuality({ link = row.link })
	local overlap = entry.mine and W.Overlap(entry.who) or nil

	row.icon:SetItem(W.DropIcon({ link = row.link }), quality)
	row.icon:SetWished(entry.mine)
	local tagWidth = overlapTag(row, overlap, entry.who)
	row.name:SetWidth(row.textWidth - (tagWidth > 0 and tagWidth + 6 or 0)) -- the tag ends 6px short of the button
	row.name:SetText(entry.name or ("Item " .. id))
	row.name:SetTextColor(ns.QualityColor(quality))
	if source then
		row.where:SetText(grouped and source.boss or source.text)
	else
		row.where:SetText("")
	end
	if entry.who.count > 0 then
		W.FitWanters(row.wanters, entry.who, row.textWidth)
	else
		row.wanters:SetText(("|c%s%s|r"):format(W.FAINT_HEX, nobodyText()))
	end
	paint(row, quality, overlap)

	row.remove:SetShown(view ~= "everyone")
	row.toggle:SetShown(view == "everyone")
	row.toggle.mark:SetDesaturated(not entry.mine)
	setHover(row, false)

	if not (Item and Item.CreateFromItemID) then return end
	local data = Item:CreateFromItemID(id)
	if data:IsItemEmpty() then return end
	data:ContinueOnItemLoad(function()
		if row.itemID ~= id then return end -- the row has moved on to another item
		local name = data:GetItemName()
		if name then
			row.name:SetText(name)
			row.itemName = row.itemName or name
		end
		row.link = data:GetItemLink() or row.link
		local loaded = source and source.quality or data:GetItemQuality()
		row.icon:SetItem(data:GetItemIcon(), loaded)
		row.name:SetTextColor(ns.QualityColor(loaded))
		paint(row, loaded, overlap)
	end)
end

-- Person rows -------------------------------------------------------------------------------------------

local function createPersonRow(parent, width, onPick)
	local row = createCard(parent, width, PERSON_HEIGHT, "Button")
	row.icon = row:CreateTexture(nil, "ARTWORK")
	row.icon:SetSize(24, 24)
	row.icon:SetPoint("LEFT", 12, 0)
	row.name = W.Text(row, "GameFontNormal")
	row.name:SetPoint("TOPLEFT", 46, -6)
	row.name:SetWidth(width - 46 - 160)
	row.name:SetWordWrap(false)
	row.info = W.Text(row, "GameFontHighlightSmall")
	row.info:SetPoint("TOPLEFT", row.name, "BOTTOMLEFT", 0, -3)
	row.info:SetTextColor(0.6, 0.6, 0.6)
	row.arrow = row:CreateTexture(nil, "ARTWORK")
	row.arrow:SetTexture("Interface\\ChatFrame\\ChatFrameExpandArrow")
	row.arrow:SetSize(14, 14)
	row.arrow:SetPoint("RIGHT", -12, 0)
	row.arrow:SetAlpha(0.6)
	row.tag = createTag(row)
	row.tag:SetPoint("RIGHT", row.arrow, "LEFT", -10, 0)
	row:SetScript("OnClick", function(self) onPick(self.person) end)
	row:SetScript("OnEnter", function(self)
		self.hover:Show()
		self.arrow:SetAlpha(1)
	end)
	row:SetScript("OnLeave", function(self)
		self.hover:Hide()
		self.arrow:SetAlpha(0.6)
	end)
	return row
end

local function setPersonRow(row, p)
	row.person = p.name
	local color = p.class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[p.class]
	local r, g, b = 0.6, 0.6, 0.6
	if color then r, g, b = color.r, color.g, color.b end
	row.strip:SetColorTexture(r, g, b, 0.9)
	if row.wash.SetGradient and CreateColor then
		row.wash:SetGradient("HORIZONTAL", CreateColor(r, g, b, 0.14), CreateColor(r, g, b, 0))
	else
		row.wash:SetColorTexture(r, g, b, 0.08)
	end
	if not (p.class and row.icon:SetAtlas("classicon-" .. p.class:lower())) then
		row.icon:SetTexture("Interface\\Icons\\INV_Misc_QuestionMark")
	end
	row.name:SetText(ns.ColorName(p.name, p.class))
	row.info:SetText(("%s  |c%s·|r  %s"):format(p.where == "group" and "Group" or "Guild", W.FAINT_HEX,
		plural(p.count, "item", "items")))
	if p.mine > 0 then
		setTag(row.tag, p.where == "group" and W.CONTESTED or ns.Wishlist.RIM, ("%d of yours"):format(p.mine))
	else
		setTag(row.tag, nil)
	end
	row.hover:Hide()
	row.arrow:SetAlpha(0.6)
end

-- Dungeon sections --------------------------------------------------------------------------------------

local function createSection(parent, width, onToggle)
	local s = CreateFrame("Button", nil, parent)
	s:SetSize(width, SECTION_HEIGHT)
	s.width = width
	s.fold = s:CreateTexture(nil, "ARTWORK")
	s.fold:SetSize(14, 14)
	s.fold:SetPoint("LEFT", 4, 0)
	s.text = W.Text(s, "GameFontNormal")
	s.text:SetPoint("LEFT", s.fold, "RIGHT", 6, 0)
	s.text:SetWordWrap(false)
	s.count = W.Text(s, "GameFontDisableSmall")
	s.count:SetPoint("LEFT", s.text, "RIGHT", 6, 0)
	s.line = W.Hairline(s)
	s.line:SetPoint("LEFT", s.count, "RIGHT", 8, 0)
	s.line:SetPoint("RIGHT", -4, 0)
	local hover = s:CreateTexture(nil, "HIGHLIGHT")
	hover:SetAllPoints()
	hover:SetColorTexture(1, 1, 1, 0.04)
	s:SetScript("OnClick", function(self) onToggle(self.key) end)
	return s
end

local function setSection(s, line)
	s.key = line.key
	s.fold:SetTexture(line.folded and "Interface\\Buttons\\UI-PlusButton-Up" or "Interface\\Buttons\\UI-MinusButton-Up")
	s.text:SetText(line.key)
	s.text:SetWidth(math.min(W.StringWidth(s.text), s.width - 80))
	s.count:SetText(line.count)
end

-- Text ----------------------------------------------------------------------------------------------------

local function emptyText(view)
	if view == "mine" then
		return ns.DungeonJournal.IsHooked() and "Nothing here yet. Right-click an item in DungeonJournal to add it."
			or "Nothing here yet. Items are added from DungeonJournal, which isn't loaded."
	end
	if view == "overlaps" then
		return "No one else wants anything on your list."
	end
	if ns.settings.wantsFrom == "group" and not (IsInGroup and IsInGroup()) then
		return "You're not in a group."
	end
	return "No one has shared a wishlist yet."
end

local function tabLabel(text, count, color)
	if count == 0 then return text end
	return ("%s  |c%s%d|r"):format(text, color or "ffb0b0b0", count)
end

-- Panel -------------------------------------------------------------------------------------------------

-- Returns the panel, with :Refresh(). It fills whatever it's anchored to.
function WishlistPanel.Create(parent, width)
	local panel = CreateFrame("Frame", nil, parent)
	WishlistPanel.panel = panel -- there's one, on the settings window's Wishlist tab
	local rowWidth = width - 2 * INSET_PAD - 12 -- inside the inset, clear of the scroll thumb
	panel.view = "mine"
	panel.search = ""
	panel.dungeon = nil -- a dungeon's name, or nil for all
	panel.person = nil -- Everyone, narrowed to this person's list
	panel.sort = {}
	for k, v in pairs(DEFAULT_SORT) do panel.sort[k] = v end
	panel.folded = {} -- dungeon -> true when its section is folded away

	local function reset()
		panel.scroll:SetVerticalScroll(0)
		panel:Refresh()
	end

	-- The list sits in a sunken inset, like the game's own lists, with the views as tabs on top of it.
	panel.inset = W.Inset(panel)
	panel.inset:SetPoint("TOPLEFT", 0, -TOOLBAR)
	panel.inset:SetPoint("BOTTOMRIGHT")

	panel.tabs = W.TopTabs(panel, VIEWS, function(key)
		panel.view = key
		panel.person = nil
		reset()
	end)
	panel.tabs.minTabWidth = 70
	panel.tabs:SetPoint("BOTTOMLEFT", panel.inset, "TOPLEFT", 8, -1)

	-- Your group's lists always count; guildmates' only when this is ticked.
	panel.guild = W.Check(panel, "Include guildmates", nil,
		function() return ns.settings.wantsFrom == "guild" end,
		function(on)
			ns.settings.wantsFrom = on and "guild" or "group"
			ns.Sharing.ScopeChanged()
		end)
	panel.guild:SetPoint("RIGHT", panel, "TOPRIGHT", -(W.StringWidth(panel.guild.label) + 8), -TOOLBAR / 2 + 1)

	-- Filters, across the top of the inset.
	local bar = CreateFrame("Frame", nil, panel.inset)
	bar:SetPoint("TOPLEFT", INSET_PAD + 4, -INSET_PAD)
	bar:SetPoint("TOPRIGHT", -(INSET_PAD + 4), -INSET_PAD)
	bar:SetHeight(FILTERS - 8)
	panel.filters = bar

	panel.searchBox = W.Input(bar, SEARCH_WIDTH, "Search")
	panel.searchBox:SetPoint("LEFT", 4, 0)
	panel.searchBox:HookScript("OnTextChanged", function(self)
		local q = (self:GetText() or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
		if q ~= panel.search then
			panel.search = q
			reset()
		end
	end)

	-- In place of the search while Everyone is narrowed to one person: their name, and an x to go back.
	panel.chip = CreateFrame("Button", nil, bar, "BackdropTemplate")
	panel.chip:SetSize(SEARCH_WIDTH, 20)
	panel.chip:SetPoint("LEFT", 0, 0)
	panel.chip:SetBackdrop(W.FLAT_BACKDROP)
	panel.chip:SetBackdropColor(1, 0.82, 0, 0.12)
	panel.chip:SetBackdropBorderColor(1, 0.82, 0, 0.6)
	panel.chip.text = W.Text(panel.chip, "GameFontHighlightSmall")
	panel.chip.text:SetPoint("LEFT", 8, 0)
	panel.chip.text:SetPoint("RIGHT", -20, 0)
	panel.chip.text:SetWordWrap(false)
	panel.chip.x = W.Text(panel.chip, "GameFontNormal")
	panel.chip.x:SetPoint("RIGHT", -6, 0)
	panel.chip.x:SetText("\195\151")
	panel.chip:SetScript("OnEnter", function(self) self:SetBackdropBorderColor(1, 0.82, 0, 1) end)
	panel.chip:SetScript("OnLeave", function(self) self:SetBackdropBorderColor(1, 0.82, 0, 0.6) end)
	panel.chip:SetScript("OnClick", function()
		panel.person = nil
		reset()
	end)
	panel.chip:Hide()

	panel.dungeonMenu = W.Dropdown(bar, DUNGEON_WIDTH)
	panel.dungeonMenu:SetPoint("LEFT", SEARCH_WIDTH + 16, 0)
	panel.dungeonMenu:SetScript("OnClick", function(self)
		local items = { { text = "All dungeons", checked = panel.dungeon == nil,
			onClick = function() panel.dungeon = nil; reset() end } }
		local list = self.dungeons or {}
		if #list > 0 then table.insert(items, { separator = true }) end
		for _, d in ipairs(list) do
			table.insert(items, {
				text = ("%s  |cff8c8c8c%d|r"):format(d.name, d.count),
				checked = panel.dungeon == d.name,
				onClick = function() panel.dungeon = d.name; reset() end,
			})
		end
		if W.Menu() and W.Menu():IsShown() and W.Menu().anchor == self then
			W.CloseMenu()
		else
			W.ShowMenu(self, items)
		end
	end)

	panel.sortMenu = W.Dropdown(bar, SORT_WIDTH)
	panel.sortMenu:SetPoint("RIGHT", -4, 0)
	panel.sortMenu:SetScript("OnClick", function(self)
		local items = {}
		for _, s in ipairs(SORTS) do
			table.insert(items, { text = s[2], checked = panel.sort[panel.view] == s[1],
				onClick = function() panel.sort[panel.view] = s[1]; reset() end })
		end
		if W.Menu() and W.Menu():IsShown() and W.Menu().anchor == self then
			W.CloseMenu()
		else
			W.ShowMenu(self, items)
		end
	end)

	local line = W.Hairline(panel.inset)
	line:SetPoint("TOPLEFT", INSET_PAD, -FILTERS)
	line:SetPoint("TOPRIGHT", -INSET_PAD, -FILTERS)

	panel.scroll, panel.list = W.ScrollArea(panel.inset)
	panel.scroll:SetPoint("TOPLEFT", INSET_PAD, -(FILTERS + INSET_PAD))
	panel.scroll:SetPoint("BOTTOMRIGHT", -(INSET_PAD + 10), INSET_PAD)

	panel.emptyIcon = panel.inset:CreateTexture(nil, "ARTWORK")
	panel.emptyIcon:SetTexture(ns.Wishlist.MARK)
	panel.emptyIcon:SetSize(40, 40)
	panel.emptyIcon:SetPoint("BOTTOM", panel.inset, "CENTER", 0, 20)
	panel.emptyIcon:SetDesaturated(true)
	panel.emptyIcon:SetAlpha(0.35)
	panel.empty = W.Text(panel.inset, "GameFontDisable")
	panel.empty:SetPoint("TOP", panel.emptyIcon, "BOTTOM", 0, -10)
	panel.empty:SetWidth(width - 70)
	panel.empty:SetJustifyH("CENTER")
	panel.clear = W.Button(panel.inset, "Clear filters", 110, 22)
	panel.clear:SetPoint("TOP", panel.empty, "BOTTOM", 0, -10)
	panel.clear:SetScript("OnClick", function()
		panel.search, panel.dungeon, panel.person = "", nil, nil
		panel.searchBox:SetText("")
		reset()
	end)

	panel.rows, panel.people, panel.sections = {}, {}, {}

	local function pickPerson(name)
		panel.view, panel.person = "everyone", name
		reset()
	end

	local function toggleSection(key)
		panel.folded[key] = not panel.folded[key] or nil
		panel:Refresh()
	end

	-- The nth row of a kind, made when first needed.
	local function take(pool, n, make)
		local row = pool[n]
		if not row then
			row = make()
			pool[n] = row
		end
		row:ClearAllPoints()
		row:Show()
		return row
	end

	function panel:Refresh()
		local view = self.view
		local query = self.search

		-- Tab counts are before any filtering.
		local mine, overlaps, everyone = collect("mine"), collect("overlaps"), collect("everyone")
		local contested = 0
		for _, e in ipairs(overlaps) do
			if #e.who.group > 0 then contested = contested + 1 end
		end
		self.tabs:SetLabel("mine", tabLabel("Mine", #mine))
		self.tabs:SetLabel("overlaps", tabLabel("Overlaps", #overlaps, contested > 0 and W.CONTESTED_HEX or nil))
		self.tabs:SetLabel("everyone", tabLabel("Everyone", #everyone))
		self.tabs:SetLabel("people", tabLabel("People", #ns.Sharing.People()))
		self.tabs:Select(view)
		self.guild:Refresh()

		-- What the view shows, before and after the filters.
		local base = view == "mine" and mine or view == "overlaps" and overlaps
			or view == "everyone" and collect("everyone", self.person) or everyone
		local dungeons = dungeonsIn(base)
		local lines, total = {}, 0
		if view == "people" then
			local folks = peopleEntries(self.dungeon, query)
			total = #folks
			for _, p in ipairs(folks) do table.insert(lines, { kind = "person", person = p }) end
		else
			local items = {}
			for _, e in ipairs(base) do
				if (not self.dungeon or dungeonOf(e) == self.dungeon) and matches(e, query) then
					table.insert(items, e)
				end
			end
			total = #items
			local sort = self.sort[view]
			table.sort(items, SORTERS[sort])
			local section
			for _, e in ipairs(items) do
				if sort == "dungeon" and (not section or section.key ~= dungeonOf(e)) then
					section = { kind = "section", key = dungeonOf(e), count = 0, folded = self.folded[dungeonOf(e)] }
					table.insert(lines, section)
				end
				if section then section.count = section.count + 1 end
				if not (section and section.folded) then
					table.insert(lines, { kind = "item", entry = e, grouped = sort == "dungeon" })
				end
			end
		end

		-- Filter bar.
		self.searchBox:SetShown(self.person == nil)
		self.chip:SetShown(self.person ~= nil)
		if self.person then
			local class
			for _, p in ipairs(ns.Sharing.People()) do
				if p.name == self.person then class = p.class end
			end
			self.chip.text:SetText(("%s's list"):format(ns.ColorName(self.person, class)))
		end
		self.dungeonMenu.dungeons = view == "people" and dungeonsIn(everyone) or dungeons
		self.dungeonMenu.Text:SetText(self.dungeon or "All dungeons")
		self.sortMenu:SetShown(view ~= "people")
		for _, s in ipairs(SORTS) do
			if s[1] == self.sort[view] then self.sortMenu.Text:SetText(s[2]) end
		end

		-- The list.
		for _, pool in ipairs({ self.rows, self.people, self.sections }) do
			for _, row in ipairs(pool) do row:Hide() end
		end
		local used = { item = 0, person = 0, section = 0 }
		local y = 0
		for i, l in ipairs(lines) do
			local row, height
			if l.kind == "section" then
				used.section = used.section + 1
				row = take(self.sections, used.section, function() return createSection(self.list, rowWidth, toggleSection) end)
				setSection(row, l)
				height = SECTION_HEIGHT
				if i > 1 then y = y - 4 end -- a little air above each dungeon
			elseif l.kind == "person" then
				used.person = used.person + 1
				row = take(self.people, used.person, function() return createPersonRow(self.list, rowWidth, pickPerson) end)
				setPersonRow(row, l.person)
				height = PERSON_HEIGHT
			else
				used.item = used.item + 1
				row = take(self.rows, used.item, function() return createRow(self.list, rowWidth) end)
				setRow(row, l.entry, view, l.grouped)
				height = ROW_HEIGHT
			end
			row:SetPoint("TOPLEFT", 0, y)
			y = y - height - ROW_GAP
		end
		local height = math.max(1, -y - ROW_GAP)
		self.list:SetSize(rowWidth, height)

		-- Nothing to show: say why, and offer to clear the filters if they're the reason.
		local filtered = query ~= "" or self.dungeon ~= nil or self.person ~= nil
		local nothing = total == 0
		self.empty:SetShown(nothing)
		self.emptyIcon:SetShown(nothing)
		local hasAny = view == "people" and #ns.Sharing.People() > 0 or view ~= "people" and #base > 0
		self.clear:SetShown(nothing and filtered and (hasAny or self.person ~= nil))
		if nothing then
			self.empty:SetText((filtered and hasAny) and "Nothing matches." or emptyText(view))
		end

		-- Taking off the last row mustn't leave the list scrolled past its end.
		local most = math.max(0, height - (self.scroll:GetHeight() or 0))
		self.scroll:SetVerticalScroll(math.min(most, self.scroll:GetVerticalScroll() or 0))
		self.scroll.UpdateThumb()
	end

	return panel
end
