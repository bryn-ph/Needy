"""Load the addon in TOC order against a mocked WoW API and exercise the main paths: test mode end to end,
the roll log, settings, roster fitting, dragging the roll bars, and the awards maths."""
import pathlib, sys
from lupa import lua51

root = pathlib.Path(__file__).resolve().parents[1]
addon = root / "Needy"
lua = lua51.LuaRuntime(unpack_returned_tuples=True)


MOCK = r"""
local printed = {}
__printed = printed
function print(...)
  local t = {}
  for i = 1, select("#", ...) do t[#t + 1] = tostring(select(i, ...)) end
  printed[#printed + 1] = table.concat(t, " ")
end
date = os.date
time = os.time
local now = 1000
function GetTime() return now end
function __advance(s) now = now + s end

-- Timers run when __flush() is called, in due-time order.
local timers = {}
C_Timer = { After = function(delay, fn) timers[#timers + 1] = { at = now + delay, fn = fn } end }
function __flush(seconds)
  local stop = now + (seconds or 1000)
  while true do
    table.sort(timers, function(a, b) return a.at < b.at end)
    local t = timers[1]
    if not t or t.at > stop then break end
    table.remove(timers, 1)
    if t.at > now then now = t.at end
    t.fn()
  end
  if now < stop then now = stop end
end

-- Frames: any unknown method is a no-op returning nil; a few track state.
local Obj = {}
local function newObj(kind)
  local o = setmetatable({ __kind = kind, __shown = true, __scripts = {}, __text = "" }, Obj)
  return o
end
Obj.__index = function(self, key)
  local m = rawget(Obj, key)
  if m then return m end
  if type(key) == "string" and key:match("^Create") then
    return function() return newObj(key) end
  end
  if type(key) == "string" and key:match("^%u") then
    return function() return nil end
  end
end
function Obj:Show() self.__shown = true end
function Obj:Hide() self.__shown = false; local f = self.__scripts.OnHide; if f then f(self) end end
function Obj:SetShown(v) if v then self:Show() else self:Hide() end end
function Obj:IsShown() return self.__shown end
function Obj:IsVisible() return self.__shown end
function Obj:SetAlpha(a) self.__alpha = a end
function Obj:GetAlpha() return self.__alpha or 1 end
function Obj:SetScript(name, fn) self.__scripts[name] = fn end
function Obj:HookScript(name, fn) self.__scripts[name] = fn end
function Obj:GetScript(name) return self.__scripts[name] end
function Obj:SetText(t) self.__text = t end
function Obj:GetText() return self.__text end
function Obj:CreateTexture() return newObj("Texture") end
function Obj:CreateFontString() return newObj("FontString") end
function Obj:GetNormalTexture() return newObj("Texture") end
function Obj:SetEnabled(v) self.__enabled = v end
function Obj:IsEnabled() return self.__enabled ~= false end
function Obj:GetHeight() return 0 end
function Obj:SetSize(w, h) self.__width, self.__height = w, h end
function Obj:SetWidth(w) self.__width = w end
function Obj:SetHeight(h) self.__height = h end
function Obj:GetFrameLevel() return 1 end
function Obj:GetEffectiveScale() return 1 end
function Obj:GetScale() return 1 end
function Obj:GetStringHeight() return 12 end
function Obj:GetWidth() return 0 end
function Obj:GetChildren() return end
function Obj:GetVerticalScroll() return 0 end
function Obj:GetChecked() return false end
function Obj:Click() local f = self.__scripts.OnClick; if f then f(self, "LeftButton") end end
function Obj:CreateAnimationGroup() return newObj("AnimationGroup") end
function Obj:CreateAnimation() return newObj("Animation") end
function Obj:GetPoint() return "CENTER", nil, "CENTER", 0, 0 end
function Obj:SetBackdrop(b) self.__backdrop = b end
function Obj:SetBackdropColor(r, g, b, a) self.__bg = { r, g, b, a } end
function Obj:SetBackdropBorderColor(r, g, b, a) self.__edge = { r, g, b, a } end
function Obj:SetVertexColor(r, g, b, a) self.__color = { r, g, b, a } end
function Obj:SetAtlas(a) self.__atlas = a end
function Obj:SetValue(v) self.__value = v end
function Obj:SetFontObject(f) self.__font = f end
function Obj:SetPoint(...) self.__points = self.__points or {}; table.insert(self.__points, { ... }) end
function Obj:ClearAllPoints() self.__points = {} end

__frames = {}
function CreateFrame(kind, name, parent, template)
  local o = newObj(kind)
  o.__template = template
  if template and template:find("ButtonFrameTemplate") then o.__shown = false end
  if name then _G[name] = o end
  __frames[#__frames + 1] = o
  return o
end
UIParent = newObj("Frame")
Minimap = newObj("Minimap")
function CreateFont(name) local f = newObj("Font"); _G[name] = f; return f end
function GetCursorPosition() return 0, 0 end
STANDARD_TEXT_FONT = "Fonts\\FRIZQT__.TTF"
UISpecialFrames = {}
SlashCmdList = {}
GameTooltip = newObj("GameTooltip")
RAID_CLASS_COLORS = setmetatable({}, { __index = function() return { colorStr = "ffffffff" } end })
function UnitName() return "Tester" end
function UnitClass() return "Mage", "MAGE" end
function IsInInstance() return false, "none" end
function GetInstanceInfo() return "Nowhere", "none", 0, "", 5, 0, false, 0 end
function Ambiguate(n) return (n:gsub("%-.*$", "")) end
function geterrorhandler() return function(e) error(e, 0) end end
function hooksecurefunc(tbl, key, hook)
  local orig = tbl[key]
  tbl[key] = function(...) orig(...); hook(...) end
end
function CreateColor(r, g, b, a) return { r = r, g = g, b = b, a = a } end
SOUNDKIT = { UI_LEGENDARY_LOOT_TOAST = 63971 }
__sounds = {}
function PlaySound(id, channel) __sounds[#__sounds + 1] = id end

-- The parts of DungeonJournal that Needy hooks.
local journal = {}
ForeverDungeonJournal_NS = journal
function journal.ShowItemFavouriteMenu()
  local menu = journal.favouriteContextMenu
  if not menu then
    menu = newObj("Frame")
    menu.button = newObj("Button")
    journal.favouriteContextMenu = menu
  end
  menu:Show()
end
function journal.HideItemFavouriteMenu() journal.favouriteContextMenu:Hide() end
function journal.UpdateFavouriteIndicator() end
journal.ORDER = { "Deep Cave" }
journal.DB = { ["Deep Cave"] = { bosses = {
  { name = "Recipes", recipeTab = true, loot = { { 4242, "Shiny Hat", "Head", 3 } } },
  { name = "Big Troll", loot = { { 4242, "Shiny Hat", "Head", 3 } } },
} } }
__sent = {}
__lockdown = false
C_ChatInfo = {
  RegisterAddonMessagePrefix = function() return 0 end,
  InChatMessagingLockdown = function() return __lockdown end,
  -- True on every normal realm (it's for Blizzard's cooldown broadcaster); addon messages still go out.
  AreOutgoingAddonChatMessagesRestricted = function() return true end,
  SendAddonMessage = function(prefix, text, channel) __sent[#__sent + 1] = { prefix = prefix, text = text, channel = channel }; return 0 end,
}
function IsInGuild() return true end
function GetGuildInfo() return "The Guild" end
function GetNormalizedRealmName() return "Realm" end
Enum = { TooltipDataType = { Item = 0 } }
__tooltipHooks = {}
TooltipDataProcessor = { AddTooltipPostCall = function(_, fn) __tooltipHooks[#__tooltipHooks + 1] = fn end }
function RollOnLoot(id, t) __lastRoll = { id, t } end

local nextItem = 0
Item = { CreateFromItemID = function(_, id)
  return {
    IsItemEmpty = function() return false end,
    ContinueOnItemLoad = function(self, fn) C_Timer.After(0, fn) end,
    GetItemName = function() return "Item " .. id end,
    GetItemLink = function() return "|cffa335ee|Hitem:" .. id .. "::::::::|h[Item " .. id .. "]|h|r" end,
    GetItemQuality = function() return 4 end,
    GetItemIcon = function() return 134400 end,
  }
end }
C_Item = { GetItemInfoInstant = function(id) return id, "Armor", "Plate", "INVTYPE_CHEST", 134400 end }
"""

lua.execute(MOCK)
toc = (addon / "Needy.toc").read_text(encoding="utf-8")
files = [l.strip() for l in toc.splitlines() if l.strip() and not l.startswith("#")]
ns = lua.eval("{}")
for f in files:
    path = addon / f.replace("\\", "/")
    chunk = lua.eval("function(src, name) return assert(loadstring(src, name)) end")(path.read_text(encoding="utf-8"), "@" + f)
    chunk("Needy", ns)

run = lua.eval("""function(ns)
  -- Fire ADDON_LOADED through the event frame (the first frame Init.lua created).
  local ef = __frames[1]
  ef.__scripts.OnEvent(ef, "ADDON_LOADED", "Needy")
  ef.__scripts.OnEvent(ef, "PLAYER_ENTERING_WORLD")
  assert(ns.settings and ns.settings.replaceBlizzard == true, "settings loaded")

  ef.__scripts.OnEvent(ef, "PLAYER_LOGIN")
  -- Live test: three bars appear, we click Need on the first, everything resolves.
  SlashCmdList.NEEDY("test")
  __flush(0.5)
  local rolls = 0
  for id, roll in pairs(ns.LootSource.All()) do rolls = rolls + 1 end
  assert(rolls == 3, "three fake rolls, got " .. rolls)
  local firstID
  for id, roll in pairs(ns.LootSource.All()) do
    if roll.canNeed then firstID = id; ns.LootSource.Choose(roll, "need") break end
  end
  __flush(40)
  local s = ns.Tracker.testSession
  assert(s and #s.drops == 3, "three drops recorded")
  assert(_G.NeedyLogTab:IsShown(), "roll log tab shows during a run")
  assert(not _G.NeedyLog:IsShown(), "roll log starts tucked away")
  ns.RollLog.Toggle()
  assert(_G.NeedyLog:IsShown(), "clicking the tab opens the log")
  -- Bars animate their results: run their OnUpdates past the reveal.
  for _, f in ipairs(__frames) do
    local u = f.__scripts.OnUpdate
    if u and f.roll then u(f, 0.1) end
  end
  SlashCmdList.NEEDY("log")
  assert(not _G.NeedyLogTab:IsShown(), "/needy log hides it")
  SlashCmdList.NEEDY("log")
  for _, d in ipairs(s.drops) do
    assert(d.winner or d.allPassed, "every test drop resolved")
  end
  if firstID then
    local d
    for _, x in ipairs(s.drops) do if x.key == "test:" .. firstID then d = x end end
    assert(d.rolls.Tester.choice == "need", "our choice recorded")
    assert(type(d.rolls.Tester.roll) == "number", "we got a roll number")
  end
  SlashCmdList.NEEDY("test end")
  assert(ns.Tracker.testSession == nil, "test session finished")
  assert(not _G.NeedyLogTab:IsShown(), "roll log hides when the run ends")
  assert(_G.NeedySummary and _G.NeedySummary:IsShown(), "summary window shown")

  -- Simulated run: awards include the obvious ones.
  _G.NeedySummary:Hide()
  math.randomseed(7)
  SlashCmdList.NEEDY("test run")
  __flush(1)
  local last = ns.Tracker.lastTest
  assert(last and #last.drops == 12, "simulated run has 12 drops")
  local awards = ns.Titles.Compute(last)
  -- The run is random (and Lua versions differ), so just check the standouts each get something.
  do
    local st = ns.Titles.Stats(last)
    local awarded = {}
    for _, a in ipairs(awards) do
      for _, pl in ipairs(a.players) do awarded[pl.name] = true end
    end
    local function topAwarded(field)
      local best = -1
      for _, s in pairs(st) do best = math.max(best, s[field]) end
      for name, s in pairs(st) do
        if s[field] == best and awarded[name] then return true end
      end
      return false
    end
    assert(topAwarded("needs"), "the hoarder gets an award")
    assert(topAwarded("passes"), "so does the saint")
  end
  SlashCmdList.NEEDY("summary")
  -- Awards and Stats tabs of the Run Report.
  local report = _G.NeedySummary
  assert(report.awardsPage:IsShown() and not report.statsPage:IsShown(), "report opens on Awards")
  _G.NeedySummaryTab2:Click()
  assert(report.statsPage:IsShown() and not report.awardsPage:IsShown(), "Stats tab shows the stats")
  assert(report.statsPage.tiles.items.value:GetText() == "12", "stats count the run's 12 items")
  assert(#report.statsPage.rows >= 6, "a line for each of the six players")
  local statsHeight = report.__height
  _G.NeedySummaryTab1:Click()
  assert(report.awardsPage:IsShown() and not report.statsPage:IsShown(), "Awards tab switches back")
  local cardsShown = 0
  for _, f in ipairs(__frames) do
    if f.players and f.iconFrame and f:IsShown() then cardsShown = cardsShown + 1 end
  end
  assert(cardsShown == #ns.Titles.Compute(last), "a card per award")
  assert(report.__width <= 440 and report.__height <= 470, "the report is small")
  local quiet = { startTime = time(), endTime = time(), instanceName = "Quiet", drops = {} }
  ns.SummaryWindow.Show(quiet)
  assert(report.awardsPage.empty:IsShown() and report.__height < statsHeight, "and shrinks to fit")
  ns.SummaryWindow.Show(last)
  SlashCmdList.NEEDY("history")
  SlashCmdList.NEEDY("options")
  assert(_G.NeedySettings:IsShown(), "settings window opens")
  assert(_G.NeedyMinimapButton:IsShown(), "minimap icon shown")
  _G.NeedySettings:Hide()
  _G.NeedyMinimapButton.__scripts.OnClick(_G.NeedyMinimapButton, "LeftButton")
  assert(_G.NeedySettings:IsShown() and ns.SettingsWindow.Current() == "wishlist", "the minimap icon opens the Wishlist tab")
  _G.NeedyMinimapButton.__scripts.OnClick(_G.NeedyMinimapButton, "LeftButton")
  assert(not _G.NeedySettings:IsShown(), "and closes it again")
  SlashCmdList.NEEDY("options")
  SlashCmdList.NEEDY("minimap")
  assert(not _G.NeedyMinimapButton:IsShown(), "/needy minimap hides it")
  SlashCmdList.NEEDY("help")

  -- Roster fitting: a fake fontstring whose width is 6px per visible character.
  local fs = setmetatable({}, { __index = function(t, k)
    if k == "SetText" then return function(self, txt) self.txt = txt end end
    if k == "GetUnboundedStringWidth" then return function(self)
      local plain = self.txt:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A.-|a", "XX")
      return #plain * 6
    end end
  end })
  local raid = { rolls = {} }
  for i = 1, 20 do
    raid.rolls["Player" .. i] = { choice = (i <= 6 and "need") or (i <= 12 and "greed") or (i <= 18 and "pass") or "none", class = "MAGE" }
  end
  local wide = ns.Widgets.FitRoster(fs, raid, 100000)
  assert(wide:find("Player18"), "wide line lists everyone")
  local narrow = ns.Widgets.FitRoster(fs, raid, 120)
  assert(not narrow:find("Player"), "narrow line falls back to counts: " .. narrow)
  local mid = ns.Widgets.FitRoster(fs, raid, 600)
  assert(mid:find("Player") and mid:find("+"), "medium line keeps top names with +N: " .. mid)

  -- Unlock, drag the handle, centre it, lock.
  SlashCmdList.NEEDY("unlock")
  local a = _G.NeedyAnchor
  a.__scripts.OnMouseDown(a, "LeftButton")
  a.__scripts.OnUpdate(a, 0.1)
  a.__scripts.OnMouseUp(a)
  assert(ns.settings.position and ns.settings.position[1] == "CENTER", "drag saves a centre-relative position")
  a.centre:Click()
  a.done:Click()
  assert(ns.settings.locked, "Done locks the bars")

  -- Titles maths on a hand-made session.
  local hand = { drops = {
    { key = "a", winner = "A", rolls = { A = { choice = "need", roll = 90 }, B = { choice = "need", roll = 80 }, C = { choice = "pass" } } },
    { key = "b", winner = "A", rolls = { A = { choice = "need", roll = 70 }, B = { choice = "need", roll = 60 }, C = { choice = "pass" } } },
    { key = "c", winner = "B", rolls = { A = { choice = "greed", roll = 99 }, B = { choice = "need", roll = 1 }, C = { choice = "pass" } } },
    { key = "d", rolls = { A = { choice = "none" } } }, -- unresolved: ignored
  } }
  local st = ns.Titles.Stats(hand)
  assert(st.A.needs == 2 and st.A.wins == 2 and st.A.losses == 1, "A stats")
  assert(st.B.losses == 2 and st.B.seconds == 2, "B lost twice, second twice")
  assert(st.C.passes == 3, "C passed 3 times")
  local totals = ns.Titles.Totals(hand)
  assert(totals.items == 3 and totals.unfinished == 1, "totals count finished drops only")
  assert(totals.needWins == 3 and totals.greedWins == 0 and totals.allPassed == 0, "how the items were won")
  assert(totals.rolls == 6 and totals.high == 99 and totals.low == 1, "roll count and extremes")
  assert(math.abs(totals.average - 400 / 6) < 0.001, "average roll")

  -- The table: sorted by wins, blanks for someone who never rolled, and live while the run goes on.
  hand.startTime, hand.instanceName = time(), "Hand-made"
  ns.SummaryWindow.Show(hand)
  _G.NeedySummaryTab2:Click()
  local page = _G.NeedySummary.statsPage
  local function cells(i)
    local t = {}
    for c, cell in ipairs(page.rows[i].cells) do t[c] = cell:GetText() end
    return table.concat(t, ",")
  end
  assert(cells(1) == "2,+1.0,2,1,0,0", "A's line: " .. cells(1))
  assert(cells(2) == "1,-1.0,3,0,0,0", "B's line: " .. cells(2))
  assert(cells(3) == "0,-,0,0,3,0", "C's line: " .. cells(3))
  for i = 4, #page.rows do assert(not page.rows[i]:IsShown(), "leftover lines are hidden") end
  assert(page.note:GetText():find("1 unfinished roll"), "unfinished roll noted")
  hand.drops[4].allPassed = true
  ns.Fire("DROP_UPDATE", { key = "unrelated" })
  assert(page.tiles.allPassed.value:GetText() == "1", "stats update during a run")
  assert(page.note:GetText() == "", "note clears when the roll finishes")
  hand.drops[4].allPassed = nil

  -- A short run still gives each of A, B and C something: B's roll of 1 beats B needing everything, A
  -- takes the needing (or high rolls) instead, and C's passing earns theirs.
  local small = ns.Titles.Compute(hand)
  local got = {}
  for _, a in ipairs(small) do
    for _, pl in ipairs(a.players) do
      assert(not got[pl.name], "one title each")
      got[pl.name] = a.key
    end
  end
  assert(#small == 3 and got.B == "critfail" and (got.A == "hoarder" or got.A == "highroller") and got.C == "saint",
    "small run: Critical Fail, High Roller, The Saint: " .. tostring(#small) .. " " .. tostring(got.A) .. " " .. tostring(got.B) .. " " .. tostring(got.C))

  -- A longer run with clear standouts: A needs and wins everything, B rolls low and wins nothing,
  -- C passes on everything, D lets most rolls time out.
  local run = { drops = {} }
  for i = 1, 6 do
    run.drops[i] = { key = "r" .. i, winner = "A", rolls = {
      A = { choice = "need", roll = 60 + i }, B = { choice = "greed", roll = 10 + i },
      C = { choice = "pass" }, D = { choice = i <= 4 and "none" or "pass" },
    } }
  end
  local aw = {}
  local list = ns.Titles.Compute(run)
  for _, a in ipairs(list) do aw[a.key] = a end
  assert(#list == 4, "one title each for A, B, C and D, got " .. #list)
  local aTitle = aw.hoarder or aw.golden -- A needed and won everything: either title fits
  assert(aTitle and aTitle.players[1].name == "A", "A gets Loot Hoarder or Golden Hands")
  assert(not (aw.hoarder and aw.golden), "A doesn't get both (one title each)")
  local bTitle = aw.unlucky or aw.bridesmaid -- B lost every roll, always to A: either title fits
  assert(bTitle and bTitle.players[1].name == "B" and not (aw.unlucky and aw.bridesmaid), "B gets Unlucky or Bridesmaid")
  assert(aw.saint and aw.saint.players[1].name == "C", "C is The Saint")
  assert(aw.asleep and aw.asleep.players[1].name == "D", "D is Asleep at the Wheel")

  -- A tie for the lead shares the title.
  local tie = { drops = {} }
  for i = 1, 4 do
    tie.drops[i] = { key = "t" .. i, winner = (i % 2 == 0) and "A" or "B", rolls = {
      A = { choice = "need", roll = 50 + i }, B = { choice = "need", roll = 40 + i },
    } }
  end
  local shared
  for _, a in ipairs(ns.Titles.Compute(tie)) do
    if a.key == "hoarder" then shared = a end
  end
  assert(shared and #shared.players == 2, "tied needs share Loot Hoarder")

  -- Each player keeps to one title: A rolled 100 and needed everything, B passed the most.
  local next = { drops = {} }
  for i = 1, 4 do
    next.drops[i] = { key = "n" .. i, winner = "A", rolls = {
      A = { choice = "need", roll = 101 - i }, B = { choice = "pass" }, C = { choice = i <= 3 and "pass" or "greed", roll = 5 },
    } }
  end
  local byKey = {}
  for _, a in ipairs(ns.Titles.Compute(next)) do byKey[a.key] = a.players[1].name end
  assert(byKey.saint == "B", "B passed most: The Saint")
  assert(byKey.natural100 == "A" or byKey.hoarder == "A", "A has a title of their own")

  -- Greeding everything earns Greedy Goblin; winning far more than the odds say earns Lucky Charm.
  local greedy = { drops = {} }
  for i = 1, 4 do
    local open = i == 4 -- nobody needed this one, so the greed won
    greedy.drops[i] = { key = "g" .. i, winner = open and "G" or "A", rolls = {
      A = { choice = open and "pass" or "need", roll = not open and 60 or nil },
      B = { choice = open and "pass" or "need", roll = not open and 30 or nil },
      G = { choice = "greed", roll = 50 },
    } }
  end
  byKey = {}
  for _, a in ipairs(ns.Titles.Compute(greedy)) do byKey[a.key] = a.players[1].name end
  assert(byKey.goblin == "G", "Greedy Goblin")
  local lucky = { drops = {} }
  for i = 1, 4 do
    lucky.drops[i] = { key = "l" .. i, winner = "A", rolls = {
      A = { choice = "need", roll = 60 }, B = { choice = "need", roll = 40 + i }, C = { choice = "need", roll = 20 + i },
    } }
  end
  byKey = {}
  for _, a in ipairs(ns.Titles.Compute(lucky)) do byKey[a.key] = a.players[1].name end
  assert(byKey.lucky == "A", "Lucky Charm")
  -- Luck: off-spec and greed have no chance against a main-spec need.
  local spec = { drops = { { key = "s", winner = "M", rolls = {
    M = { choice = "need", roll = 5 }, N = { choice = "need", roll = 4 },
    O = { choice = "need", roll = 99, offSpec = true }, G = { choice = "greed", roll = 100 },
  } } } }
  local sst = ns.Titles.Stats(spec)
  assert(ns.Titles.Luck(sst.M) == 0.5 and ns.Titles.Luck(sst.N) == -0.5, "main-spec needs split the odds")
  assert(ns.Titles.Luck(sst.O) == nil and ns.Titles.Luck(sst.G) == nil, "no chance means no luck either way")

  -- Wishlist: added from DungeonJournal's menu, marked on its rows, lights up the bar with one fanfare.
  local journal = ForeverDungeonJournal_NS
  local row = CreateFrame("Button")
  row.icon = row:CreateTexture()
  journal.UpdateFavouriteIndicator(row, 4242)
  assert(not row.needyMark:IsShown(), "no mark before it's on the list")
  journal.ShowItemFavouriteMenu(row, { 4242, "Shiny Hat" }, "Dungeon", "Boss")
  local menu = journal.favouriteContextMenu
  local entry
  for _, f in ipairs(__frames) do
    if f.mark and f.text and f.text:GetText() == "Add to Needy Wishlist" then entry = f end
  end
  assert(entry, "menu offers the wishlist")
  entry:Click()
  assert(ns.Wishlist.Has(4242) and row.needyMark:IsShown(), "item added and marked")
  assert(not menu:IsShown(), "menu closes")
  journal.ShowItemFavouriteMenu(row, { 4242, "Shiny Hat" }, "Dungeon", "Boss")
  assert(entry.text:GetText() == "Remove from Needy Wishlist", "menu offers removal")
  journal.ShowItemFavouriteMenu(row, { 4242, "Shiny Hat" }, "Dungeon", nil, { id = 1 })
  assert(not entry:IsShown(), "not offered on quest rewards")

  local function barFor(id)
    for _, f in ipairs(__frames) do
      if f.need and type(f.roll) == "table" and f.roll.id == id then return f end
    end
  end
  local function roll(id, item)
    ns.Fire("ROLL_START", { id = id, rollTime = 60000, endsAt = GetTime() + 60, isTest = true, canNeed = true,
      canGreed = true, name = "Item", quality = 3, link = "|Hitem:" .. item .. "::::|h[Item]|h" })
    return barFor(id)
  end
  local before = #__sounds
  local plain = roll(9001, 42420)
  assert(not plain.wished and #__sounds == before, "other items are left alone")
  local wanted = roll(9002, 4242)
  assert(wanted.wished and wanted.wishGlow:IsShown() and #__sounds == before + 1, "wishlist drop glows and plays")
  assert(wanted.status:GetText():find("Wishlist!"), "and says so")
  roll(9003, 4242)
  assert(#__sounds == before + 1, "items dropping together share a fanfare")
  ns.Wishlist.Toggle(4242)
  assert(not wanted.wished and not wanted.wishGlow:IsShown() and not row.needyMark:IsShown(), "removal undoes it all")

  __advance(5)
  ns.Wishlist.Toggle(9372, "Combined Sword", { 11086, 9379 })
  local piece = roll(9004, 9379)
  assert(piece.wished and #__sounds == before + 2, "a piece of a combined item counts")
  ns.RollFrame.Release(piece)
  assert(not piece.wished, "a reused bar starts plain")

  ns.Wishlist.Clear()
  SlashCmdList.NEEDY("test wish")
  __flush(0.5)
  local glowing = false
  for _, r in pairs(ns.LootSource.All()) do
    if r.wishlisted and barFor(r.id).wished then glowing = true end
  end
  assert(glowing, "/needy test wish works with an empty list")
  -- The Wishlist tab: lists what's tracked, where it drops, and takes items off.
  ns.Wishlist.Toggle(4242, "Shiny Hat")
  SlashCmdList.NEEDY("wishlist")
  local listed
  for _, f in ipairs(__frames) do
    if f.remove and f.itemID == 4242 then listed = f end
  end
  assert(listed and listed:IsShown(), "the tab lists the tracked item")
  assert(listed.where:GetText() == "Big Troll", "with its boss: " .. tostring(listed.where:GetText()))
  local deepCave
  for _, s in ipairs(ns.WishlistPanel.panel.sections) do
    if s:IsShown() and s.key == "Deep Cave" then deepCave = s end
  end
  assert(deepCave and deepCave.count:GetText() == 1, "under its dungeon")

  -- History tags the drops that are on the list, and only those.
  local past = { startTime = time(), endTime = time(), drops = {
    { key = "w", link = "|Hitem:4242::::|h[Shiny Hat]|h", rolls = {}, allPassed = true },
    { key = "o", link = "|Hitem:777::::|h[Old Boot]|h", rolls = {}, allPassed = true },
  } }
  ns.DB.SaveSession(past)
  ns.HistoryWindow.Show(past)
  local tagged, untagged
  for _, f in ipairs(__frames) do
    if f.tag and f.drop == past.drops[1] then tagged = f end
    if f.tag and f.drop == past.drops[2] then untagged = f end
  end
  assert(tagged.tag:IsShown() and not untagged.tag:IsShown(), "history tags wishlist drops only")
  listed.remove:Click()
  assert(not ns.Wishlist.Has(4242) and not listed:IsShown(), "the X takes it off the list")
  assert(not tagged.tag:IsShown(), "and off the history tag")
  -- Bar flash: off until ticked, then a halo on each new bar (gold for the wishlist) that ends by itself.
  assert(ns.settings.flashBars == false, "bar flash is off by default")
  local box
  for _, f in ipairs(__frames) do
    if f.label and f.label.GetText and f.label:GetText() == "Flash new roll bars" then box = f end
  end
  assert(box, "bar flash is in settings")
  local function tick(on)
    box.GetChecked = function() return on end
    box:Click()
  end
  local function finish(halo)
    for _ = 1, 40 do if halo:IsShown() then halo.__scripts.OnUpdate(halo, 0.1) end end
  end
  local quiet = roll(9100, 110)
  assert(not quiet.flash, "nothing is built while it's off")
  tick(true)
  assert(ns.settings.flashBars and quiet.flash and quiet.flash:IsShown(), "ticking it flashes the bars already up")
  finish(quiet.flash)
  assert(not quiet.flash:IsShown(), "the flash ends by itself")
  local plainBar = roll(9101, 111)
  assert(plainBar.flash:IsShown() and plainBar.flash.duration < 2, "a new bar flashes")
  ns.Wishlist.Toggle(222, "Wanted")
  local wishBar = roll(9102, 222)
  assert(wishBar.flash:IsShown() and wishBar.flash.duration > 2, "a wishlist bar flashes longer, in gold")
  ns.RollFrame.Release(wishBar)
  assert(not wishBar.flash:IsShown(), "a released bar takes its flash with it")
  tick(false)
  assert(not plainBar.flash:IsShown(), "unticking stops it")
  local after = roll(9103, 333)
  assert(not (after.flash and after.flash:IsShown()), "unticked, new bars don't flash")
  -- About to time out and you haven't rolled: a red pulse until you do, or it closes.
  do
    assert(ns.settings.warnBars, "the timeout flash is on by default")
    local ending = roll(9104, 444)
    ns.RollFrame.UpdateBar(ending)
    assert(not (ending.warn and ending.warn:IsShown()), "not early on")
    __advance(52)
    ns.RollFrame.UpdateBar(ending)
    assert(ending.warn and ending.warn:IsShown() and ending.warn.duration == math.huge, "flashes near the end")
    ending.roll.myChoice = "greed"
    ns.RollFrame.UpdateBar(ending)
    assert(not ending.warn:IsShown(), "stops once you roll")
    local other = roll(9105, 445)
    __advance(55)
    ns.RollFrame.UpdateBar(other)
    assert(other.warn:IsShown(), "another one near the end")
    ns.settings.warnBars = false
    ns.RollFrame.UpdateBar(other)
    assert(not other.warn:IsShown(), "unticked, it stops")
    ns.settings.warnBars = true
    ns.RollFrame.UpdateBar(other)
    other.roll.closed = true
    ns.Fire("ROLL_CLOSED", 9105)
    assert(not other.warn:IsShown(), "and stops when the roll closes")
    ns.RollFrame.Release(ending)
    ns.RollFrame.Release(other)
  end
  ns.Wishlist.Clear()

  -- The big number is yours, labelled, even when the history names you with your realm; the winner is on
  -- the result line. Pass, and there's no animation: the line says you passed. Your number arriving late is
  -- waited for.
  ns.settings.animations = true
  local nextID = 9200
  local function result(rolls, winner, later)
    nextID = nextID + 1
    local link = "|Hitem:" .. nextID .. "::::|h[Thing]|h"
    local bar = roll(nextID, nextID)
    local drop = { key = "me" .. nextID, link = link, winner = winner, rolls = rolls }
    ns.Fire("DROP_UPDATE", drop)
    if later then later(drop, bar) end
    __advance(3.5)
    ns.RollFrame.UpdateBar(bar)
    __advance(0.1)
    ns.RollFrame.UpdateBar(bar)
    return bar
  end
  local function shown(bar)
    return bar.rollAnim.RollNumber:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):match("^(%d+)|r$"), bar.rollLabel:GetText(), bar.rollLabel:IsShown()
  end
  local lost = result({ ["Tester-Realm"] = { choice = "greed", roll = 45, isSelf = true }, Grim = { choice = "need", roll = 87 } }, "Grim")
  local n, label, visible = shown(lost)
  assert(n == "45" and label == "You" and visible, "your number, labelled You: " .. tostring(n) .. " " .. tostring(label))
  assert(lost.status:GetText():find("Won by") and lost.status:GetText():find("87"), "the winner's roll is on the line")
  local th = ns.Themes.Current()
  assert(lost.statusWidth <= ns.settings.barWidth - th.text.left - th.anim.reserve, "the result line stops short of the number")
  local function animated(bar) return bar.rollAnim:IsShown() or bar.rollLabel:IsShown() end
  local passed = result({ Tester = { choice = "pass" }, Grim = { choice = "need", roll = 87 } }, "Grim")
  assert(not animated(passed), "you passed: no roll animation")
  assert(passed.status:GetText():find("You passed") and passed.status:GetText():find("87"),
    "you passed: the line says so, then the winner and their roll")
  local watched = result({ Grim = { choice = "need", roll = 87 } }, "Grim")
  assert(not animated(watched) and not watched.status:GetText():find("You passed"), "not in the roll: just the winner")
  local late = result({ Tester = { choice = "need" }, Grim = { choice = "need", roll = 87 } }, "Grim", function(drop, bar)
    assert(bar.status:GetText():find("Rolling"), "waits for your number")
    drop.rolls.Tester.roll = 12
    ns.Fire("DROP_UPDATE", drop)
  end)
  n, label = shown(late)
  assert(n == "12" and label == "You", "your late number is shown")
  local never = result({ Tester = { choice = "need" }, Grim = { choice = "need", roll = 87 } }, "Grim")
  assert(not animated(never) and never.status:GetText():find("Won by"), "gives up on a number that never comes")
  local function released(bar) return not bar:IsShown() and bar.roll == nil end
  local function tickTo(bar, seconds)
    for _ = 1, seconds * 2 do
      __advance(0.5)
      if bar.roll then ns.RollFrame.UpdateBar(bar) end
    end
  end
  -- A greed under someone's need never gets a number: no waiting for it.
  nextID = nextID + 1
  local under = roll(nextID, nextID)
  ns.Fire("DROP_UPDATE", { key = "me" .. nextID, link = "|Hitem:" .. nextID .. "::::|h[Thing]|h", winner = "Grim",
    rolls = { Tester = { choice = "greed", isSelf = true }, Grim = { choice = "need", roll = 87 } } })
  assert(under.status:GetText():find("Won by"), "greed under a need: the winner straight away")
  -- Out of it (passed, or greeded under a need) and the others are slow: the bar goes after a few seconds.
  local function closed(choice, rolls)
    nextID = nextID + 1
    local bar = roll(nextID, nextID)
    local drop = { key = "me" .. nextID, link = "|Hitem:" .. nextID .. "::::|h[Thing]|h", rolls = rolls }
    ns.Fire("DROP_UPDATE", drop)
    bar.roll.myChoice, bar.roll.closed = choice, true
    ns.Fire("ROLL_CLOSED", nextID)
    return bar, drop
  end
  local slow = closed("pass", { Tester = { choice = "pass", isSelf = true }, Grim = { choice = "none" } })
  tickTo(slow, 3)
  assert(slow:IsShown(), "a pass waits a moment for the result")
  tickTo(slow, 2)
  assert(released(slow), "then goes, rather than waiting out the others")
  local outGreed = closed("greed", { Tester = { choice = "greed", isSelf = true }, Grim = { choice = "need", roll = 50 },
    Bob = { choice = "none" } })
  tickTo(outGreed, 5)
  assert(released(outGreed), "the same for a greed under someone's need")
  -- The result arriving while it fades brings it back, with the winner.
  local caught, caughtDrop = closed("pass", { Tester = { choice = "pass", isSelf = true }, Grim = { choice = "none" } })
  tickTo(caught, 4.5)
  assert(caught:GetAlpha() < 1, "fading")
  caughtDrop.rolls.Grim = { choice = "need", roll = 66 }
  caughtDrop.winner = "Grim"
  ns.Fire("DROP_UPDATE", caughtDrop)
  ns.RollFrame.UpdateBar(caught)
  assert(caught:IsShown() and caught:GetAlpha() == 1 and caught.status:GetText():find("Grim"), "a late result still shows")
  tickTo(caught, 3)
  assert(released(caught), "and then goes as usual")
  -- Still in it (a greed nobody has needed over): waits out the roll for the result.
  local hopeful = closed("greed", { Tester = { choice = "greed", isSelf = true }, Grim = { choice = "none" } })
  tickTo(hopeful, 30)
  assert(hopeful:IsShown() and hopeful.roll, "a greed that could still win waits for the roll to end")
  tickTo(hopeful, 45)
  assert(released(hopeful), "but not forever")

  -- Leaving the instance mid-roll: bars for rolls you can't take part in any more go after a few seconds,
  -- open or not; one still open for you stays. A roll the game never closes is closed a little after its end.
  do
    local ef = __frames[1]
    local wasInside, wasInfo = IsInInstance, GetInstanceInfo
    local open = {}
    IsInInstance = function() return true, "party" end
    GetInstanceInfo = function() return "Deep Cave", "party", 1, "Normal", 5, 0, false, 321 end
    GetActiveLootRollIDs = function() local t = {} for id in pairs(open) do t[#t + 1] = id end return t end
    local function real(id)
      open[id] = true
      ns.LootSource.AddFake({ id = id, rollTime = 60000, endsAt = GetTime() + 60, canNeed = true, canGreed = true,
        name = "Real Thing", quality = 3, link = "|Hitem:" .. (8800 + id) .. "::::|h[Real Thing]|h" })
      return barFor(id)
    end
    local needed = real(701)
    needed.roll.myChoice, open[701] = "need", nil
    ns.LootSource.Close(701)
    ns.Fire("DROP_UPDATE", { key = "left701", link = "|Hitem:8801::::|h[Real Thing]|h",
      rolls = { Tester = { choice = "need", roll = 40, isSelf = true }, Grim = { choice = "none" } } })
    local untouched = real(702)
    local stillYours = real(703)
    ef.__scripts.OnEvent(ef, "ZONE_CHANGED_NEW_AREA")
    tickTo(needed, 5)
    assert(needed:IsShown() and needed.roll, "moving about inside changes nothing")
    IsInInstance = function() return false, "none" end
    open[702] = nil -- the game took it away when you left
    ef.__scripts.OnEvent(ef, "PLAYER_ENTERING_WORLD")
    assert(untouched.roll.closed and untouched.roll.left, "left: a roll that's gone is closed")
    assert(not untouched.status:GetText():find("Waiting"), "and doesn't say it's waiting")
    assert(stillYours.roll and not stillYours.roll.closed, "one still open for you stays")
    for _ = 1, 10 do
      __advance(0.5)
      for _, b in ipairs({ needed, untouched, stillYours }) do
        if b.roll then ns.RollFrame.UpdateBar(b) end
      end
    end
    assert(released(needed) and released(untouched), "left: the bars go in a few seconds, not at the roll's end")
    -- The game never sends the close: a few seconds past the end, it's closed anyway, and goes.
    tickTo(stillYours, 47)
    assert(stillYours.roll and not stillYours.roll.closed, "open until its time's up")
    tickTo(stillYours, 7)
    assert(not stillYours.roll or stillYours.roll.closed, "then closed")
    tickTo(stillYours, 5)
    assert(released(stillYours), "and gone")
    IsInInstance, GetInstanceInfo, GetActiveLootRollIDs = wasInside, wasInfo, nil
  end
  local st = ns.Titles.Stats({ drops = { { key = "z", winner = "Grim", rolls = {
    ["Tester-Realm"] = { choice = "need", roll = 3, isSelf = true }, Grim = { choice = "need", roll = 90 } } } } })
  assert(st["Tester-Realm"].isSelf and not st.Grim.isSelf, "stats know which player is you")

  -- Themes: bars, the handle and the Roll Log change look at once, including bars already up and pooled.
  -- Each theme has its own art, sizes and fonts.
  ns.settings.animations = false
  local gold = ns.Widgets.GOLD
  local function isGold(c) return c and c[1] == gold[1] and c[2] == gold[2] and c[3] == gold[3] end
  local function shownAll(parts) for _, t in ipairs(parts) do if not t:IsShown() then return false end end return true end
  local function hiddenAll(parts) for _, t in ipairs(parts) do if t:IsShown() then return false end end return true end
  assert(ns.settings.theme == "original", "Original is the default look")
  local plainOld = result({ Grim = { choice = "need" } }, nil)
  local qr0, qg0, qb0 = ns.QualityColor(3)
  assert(plainOld.__backdrop and plainOld.__backdrop.edgeFile:find("UI%-Tooltip%-Border") and plainOld.icon.style == "native"
    and not plainOld.toast and not plainOld.strip, "Original: the tooltip box and the game's icon frame, as before")
  assert(plainOld.__edge[1] == qr0 and plainOld.__edge[3] == qb0 and plainOld.__bg[4] == 0.85, "with the quality border")
  ns.settings.theme = "blizzard"
  ns.RollFrame.ApplySettings()
  local up = result({ Grim = { choice = "need" } }, nil)
  local done = result({ Grim = { choice = "need", roll = 50 } }, "Grim")
  assert(done.timer:IsShown() and done.timer.__value == 0 and not done.counting, "a finished roll keeps its timer, emptied")
  local fresh = roll(9301, 4244)
  assert(fresh.timer:IsShown() and fresh.counting and fresh.timer.__value > 0, "a new roll's timer is full and counting")
  assert(up.toast and shownAll(up.toast.panel) and shownAll(up.toast.border) and up.__backdrop == nil,
    "Blizzard: the game's roll popup art, no backdrop")
  assert(up.icon.style == "toast" and up.icon.border.__atlas == "loottoast-itemborder-blue", "Blizzard: the quality icon border")
  assert(isGold(up.toast.border[1].__color) == false, "the border takes the quality colour")
  local r, g, b = ns.Themes.TimerColor(0.1)
  assert(r == 1 and g == 1 and b == 0, "Blizzard: the yellow timer")
  local blizzardWidth = up.statusWidth
  ns.settings.theme = "modern"
  ns.RollFrame.ApplySettings()
  assert(hiddenAll(up.toast.panel) and hiddenAll(up.toast.border) and up.__backdrop, "a bar that's up switches theme")
  assert(up.strip:IsShown() and up.wash:IsShown() and up.icon.style == "flat" and up.icon.edge:IsShown()
    and not up.icon.border:IsShown(), "Modern: strip, wash and a flat icon edge")
  assert(up.name.__font == _G.NeedyModernName and up.status.__font == _G.NeedyModernSmall, "Modern: its own fonts")
  r, g, b = ns.Themes.TimerColor(0.1)
  assert(r == 1 and g < 0.5, "Modern: the timer runs green to red")
  local qr, _, qb = ns.QualityColor(3)
  assert(up.strip.__color[1] == qr and up.strip.__color[3] == qb, "the strip takes the quality colour")
  assert(up.__edge[4] == 0, "a plain item has no border")
  ns.Wishlist.Toggle(4243, "Wanted Thing")
  local wish = roll(9300, 4243)
  assert(isGold(wish.__edge) and wish.__edge[4] == 1 and isGold(wish.strip.__color), "a wishlist bar goes gold")
  ns.Wishlist.Clear()
  assert(wish.__edge[4] == 0, "and back when it's off the list")
  assert(_G.NeedyAnchor.needyTheme == "modern", "the handle follows")
  SlashCmdList.NEEDY("test")
  __flush(0.5)
  ns.RollLog.Refresh()
  assert(_G.NeedyLog.needyTheme == "modern", "the Roll Log follows")
  ns.settings.theme = "minimal"
  ns.RollFrame.ApplySettings()
  assert(not up.strip:IsShown() and up.wash:IsShown() and up.__backdrop == nil, "Minimal: no box, just the shadow")
  assert(up.icon.style == "none" and not up.icon.border:IsShown() and not up.icon.edge:IsShown(), "Minimal: a bare icon")
  assert(up.name.__font == _G.NeedyMinimalName, "Minimal: its own fonts")
  assert(up.statusWidth > blizzardWidth, "Minimal's text has more room than Blizzard's inset box")
  assert(_G.NeedyLog.needyTheme == "minimal", "the Roll Log follows again")
  ns.settings.theme = "blizzard"
  ns.RollFrame.ApplySettings()
  assert(shownAll(up.toast.panel) and up.icon.style == "toast" and up.icon.border:IsShown() and not up.wash:IsShown()
    and not up.strip:IsShown() and up.name.__font == "GameFontNormal", "and back to Blizzard")
  assert(up.statusWidth == blizzardWidth, "with its text box as before")
  NeedyDB.settings.theme = "sparkly"
  ns.DB.Init()
  assert(ns.settings.theme == "original", "an unknown theme falls back to Original")

  -- A wipe: releasing puts you outside as a ghost. The run, and its Roll Log, carry on when you run back.
  time = function() return 100000 + GetTime() end
  local ghost, inside = false, true
  UnitIsDeadOrGhost = function() return ghost end
  IsInInstance = function() if inside then return true, "party" end return false, "none" end
  GetInstanceInfo = function()
    if inside then return "Deep Cave", "party", 1, "Normal", 5, 0, false, 36 end
    return "Elwynn", "none", 0, "", 0, 0, false, 0
  end
  local function world() ef.__scripts.OnEvent(ef, "PLAYER_ENTERING_WORLD") end
  local function event(name) ef.__scripts.OnEvent(ef, name) end
  world()
  local run = ns.Tracker.session
  assert(run and run.instanceID == 36, "a run starts inside")
  ns.Fire("DROP_UPDATE", { key = "wipe1", link = "|Hitem:5::::|h[Boot]|h", winner = "Grim",
    rolls = { Grim = { choice = "need", roll = 50 } } })
  assert(#run.drops == 1, "a drop is recorded")
  _G.NeedySummary:Hide()
  ghost, inside = true, false
  world()
  assert(ns.Tracker.session == run and run.away and not run.endTime, "released outside as a ghost: the run carries on")
  assert(_G.NeedyLogTab:IsShown() and not _G.NeedySummary:IsShown(), "the Roll Log stays, and no report")
  event("ZONE_CHANGED_NEW_AREA")
  assert(ns.Tracker.session == run, "still on, running back through other zones")
  ghost, inside = false, true
  world()
  event("PLAYER_UNGHOST")
  __flush(3)
  assert(ns.Tracker.session == run and not run.away and #run.drops == 1, "back inside: the same run, drops and all")

  -- The spirit healer instead: alive outside, the run waits a while for you, then ends.
  ghost, inside = true, false
  world()
  ghost = false
  event("PLAYER_ALIVE")
  __flush(3)
  assert(ns.Tracker.session == run and run.graceUntil, "alive outside: the run waits")
  event("ZONE_CHANGED_NEW_AREA")
  assert(ns.Tracker.session == run, "walking back alive")
  __flush(5 * 60 + 2)
  assert(ns.Tracker.session == nil and run.endTime, "not back in time: the run ends")

  -- Dying again on the way back in waits for the next life; going back in carries on.
  inside = true
  world()
  local again = ns.Tracker.session
  ghost, inside = true, false
  world()
  ghost = false
  event("PLAYER_ALIVE")
  __flush(3)
  ghost = true
  world()
  assert(again.away and not again.graceUntil, "died again: no clock running")
  __flush(5 * 60 + 2)
  assert(ns.Tracker.session == again, "and the run's still on")
  ghost, inside = false, true
  world()
  assert(ns.Tracker.session == again and not again.away, "back in")

  -- Leaving alive ends the run at once, as before; so does going into another instance while away.
  inside = false
  world()
  assert(ns.Tracker.session == nil and again.endTime, "leaving alive ends it")
  inside = true
  world()
  local third = ns.Tracker.session
  ghost, inside = true, false
  world()
  GetInstanceInfo = function() return "Other Place", "party", 1, "Normal", 5, 0, false, 99 end
  ghost, inside = false, true
  world()
  assert(third.endTime and ns.Tracker.session ~= third and ns.Tracker.session.instanceID == 99,
    "a different instance: the old run ends, a new one starts")

  -- Getting a wishlist item in a run takes it off: winning its roll, or looting it outright.
  ns.Wishlist.Toggle(5001, "Won Thing")
  ns.Wishlist.Toggle(5002, "Looted Thing")
  ns.Wishlist.Toggle(5003, "Their Thing")
  ns.Fire("DROP_UPDATE", { key = "got1", link = "|Hitem:5001::::|h[Won Thing]|h", winner = "Tester",
    rolls = { Tester = { choice = "need", roll = 90, isSelf = true } } })
  assert(not ns.Wishlist.Has(5001), "winning a wishlist item takes it off")
  ns.Fire("DROP_UPDATE", { key = "got2", link = "|Hitem:5003::::|h[Their Thing]|h", winner = "Grim",
    rolls = { Grim = { choice = "need", roll = 90 }, Tester = { choice = "need", roll = 3, isSelf = true } } })
  assert(ns.Wishlist.Has(5003), "someone else winning it doesn't")
  LOOT_ITEM_SELF = "You receive loot: %s."
  LOOT_ITEM_SELF_MULTIPLE = "You receive loot: %sx%d."
  ef.__scripts.OnEvent(ef, "CHAT_MSG_LOOT", "You receive loot: |cff0070dd|Hitem:5002::::|h[Looted Thing]|h|r.")
  assert(not ns.Wishlist.Has(5002), "looting it outright does too")
  ef.__scripts.OnEvent(ef, "CHAT_MSG_LOOT", "Grim receives loot: |cff0070dd|Hitem:5003::::|h[Their Thing]|h|r.")
  assert(ns.Wishlist.Has(5003), "someone else looting it doesn't")
  ns.Fire("DROP_UPDATE", { key = "got3", link = "|Hitem:5003::::|h[Their Thing]|h", winner = "Tester", isTest = true,
    rolls = { Tester = { choice = "need", roll = 90, isSelf = true } } })
  assert(ns.Wishlist.Has(5003), "test rolls never do")
  ns.settings.removeOnLoot = false
  ef.__scripts.OnEvent(ef, "CHAT_MSG_LOOT", "You receive loot: |cff0070dd|Hitem:5003::::|h[Their Thing]|h|rx2.")
  assert(ns.Wishlist.Has(5003), "and nothing comes off with the setting off")
  ns.settings.removeOnLoot = true
  ef.__scripts.OnEvent(ef, "CHAT_MSG_LOOT", "You receive loot: |cff0070dd|Hitem:5003::::|h[Their Thing]|h|rx2.")
  assert(not ns.Wishlist.Has(5003), "several at once counts")
  __flush(6) -- the list changes go out before the sharing checks count messages

  inside = false
  world()
  IsInInstance = function() return false, "none" end
  ns.Wishlist.Toggle(5004, "Outside Thing")
  ef.__scripts.OnEvent(ef, "CHAT_MSG_LOOT", "You receive loot: |cff0070dd|Hitem:5004::::|h[Outside Thing]|h|r.")
  assert(ns.Wishlist.Has(5004), "loot outside a run leaves the list alone")
  ns.Wishlist.Toggle(5004)
  __flush(6)

  -- Sharing: your list goes out once your edits settle; others' lists come in, in parts, newest wins;
  -- hellos get one answer; nothing goes out in lockdown; their names show in DungeonJournal tooltips.
  local function sent(channel)
    local out = {}
    for _, m in ipairs(__sent) do if m.channel == channel and m.prefix == "Needy" then out[#out + 1] = m.text end end
    return out
  end
  for k in pairs(__sent) do __sent[k] = nil end
  ns.Wishlist.Toggle(4242, "Shiny Hat")
  ns.Wishlist.Toggle(77, "Boot")
  __flush(10)
  local guildOut = sent("GUILD")
  assert(#guildOut == 1 and guildOut[1]:match("^L:1:%d+:MAGE:1:1:77,4242$"), "one list after a run of edits: " .. tostring(guildOut[1]))

  local S = ns.Sharing
  S.Receive("Needy", "L:1:100:WARRIOR:1:2:11,12", "GUILD", "Grim-Realm")
  assert(#S.WhoWants(12).guild == 0, "half a list isn't used")
  S.Receive("Needy", "L:1:100:WARRIOR:2:2:13", "GUILD", "Grim-Realm")
  local who = S.WhoWants(13)
  assert(#who.guild == 1 and who.guild[1].name == "Grim" and who.guild[1].class == "WARRIOR", "a whole list is")
  S.Receive("Needy", "L:1:99:WARRIOR:1:1:55", "GUILD", "Grim-Realm")
  assert(#S.WhoWants(55).guild == 0 and #S.WhoWants(13).guild == 1, "an older list is ignored")
  S.Receive("Needy", "L:1:101:WARRIOR:1:1:55", "GUILD", "Grim")
  assert(#S.WhoWants(55).guild == 1 and #S.WhoWants(13).guild == 0, "a newer one replaces it (same person, realm or not)")
  S.Receive("Needy", "L:1:5:MAGE:1:1:55", "GUILD", "Tester-Realm")
  S.Receive("Needy", "L:1:5:MAGE:1:1:55", "WHISPER", "Other-Realm")
  S.Receive("Other", "L:1:5:MAGE:1:1:55", "GUILD", "Other-Realm")
  for _, junk in ipairs({ "L:1:x:MAGE:1:1:5", "L:1:5:MAGE:2:1:5", "L:1:5:MAGE:1:99:5", "L:2:5:MAGE:1:1:5", "L:1:5:mage:1:1:5", "L:1:5:MAGE:1:1:5;6", "" }) do
    S.Receive("Needy", junk, "GUILD", "Junk-Realm")
  end
  assert(#S.WhoWants(55).guild == 1, "ignores you, whispers, other prefixes and malformed lists")
  assert(ns.db.shared["Grim"] and not ns.db.shared["Junk"], "kept between sessions")

  for k in pairs(__sent) do __sent[k] = nil end
  __advance(120)
  S.Receive("Needy", "H:1", "GUILD", "Grim-Realm")
  S.Receive("Needy", "H:1", "GUILD", "Saffi-Realm")
  __flush(15)
  assert(#sent("GUILD") == 1, "two hellos get one answer")
  S.Receive("Needy", "H:1", "GUILD", "Pip-Realm")
  __flush(15)
  assert(#sent("GUILD") == 1, "and not again straight away")

  for k in pairs(__sent) do __sent[k] = nil end
  __lockdown = true
  ns.settings.shareWishlist = false
  S.SettingChanged()
  __flush(10)
  assert(#sent("GUILD") == 0, "nothing goes out in lockdown")
  __lockdown = false
  __flush(20)
  local off = sent("GUILD")
  assert(#off == 1 and off[1]:match("^L:1:%d+:MAGE:1:1:$"), "sharing off sends an empty list once lockdown lifts: " .. tostring(off[1]))
  ns.settings.shareWishlist = true

  -- Joining a group: a hello and your list go to the group, and group members are listed apart from the guild.
  for k in pairs(__sent) do __sent[k] = nil end
  IsInGroup = function() return true end
  GetNumGroupMembers = function() return 2 end
  UnitExists = function(unit) return unit == "party1" end
  local realUnitName = UnitName
  UnitName = function(unit) if unit == "party1" then return "Pip" end return realUnitName(unit) end
  local ef = __frames[1]
  ef.__scripts.OnEvent(ef, "GROUP_ROSTER_UPDATE")
  __flush(10)
  local party = sent("PARTY")
  assert(#party == 2 and party[1] == "H:1" and party[2]:match("^L:1:"), "joining a group says hello and shares")
  S.Receive("Needy", "L:1:7:PRIEST:1:1:55", "PARTY", "Pip-Realm")
  local w = S.WhoWants(55)
  assert(#w.group == 1 and w.group[1].name == "Pip" and #w.guild == 1, "group members listed apart from guildmates")
  ef.__scripts.OnEvent(ef, "GROUP_ROSTER_UPDATE")
  __flush(10)
  assert(#sent("PARTY") == 2, "a roster update without anyone new sends nothing")

  -- Forever names: "First Surname", with the surname where retail has the realm, a realm named "", and
  -- senders spelt "First-Surname", "First Surname", or with a server label after.
  local realRealm = GetNormalizedRealmName
  GetNormalizedRealmName = function() return "" end
  UnitName = function(unit)
    if unit == "player" then return "Tester", "Gladestorm" end
    if unit == "party1" then return "Pip", "Brightwater" end
  end
  local before = 0
  for _ in pairs(ns.db.shared) do before = before + 1 end
  S.Receive("Needy", "L:1:200:MAGE:1:1:66", "PARTY", "Tester-Gladestorm")
  S.Receive("Needy", "L:1:201:MAGE:1:1:66", "GUILD", "Tester Gladestorm-camwow12realm3abc")
  local after = 0
  for _ in pairs(ns.db.shared) do after = after + 1 end
  assert(after == before and #S.WhoWants(66).group == 0 and #S.WhoWants(66).guild == 0, "your own echoes aren't someone else")
  S.Receive("Needy", "L:1:300:ROGUE:1:1:66", "GUILD", "Oxe-Dawnbeard")
  S.Receive("Needy", "L:1:301:ROGUE:1:1:67", "GUILD", "Oxe Dawnbeard-camwow1realm2x")
  local g = S.WhoWants(67).guild
  assert(#g == 1 and g[1].name == "Oxe Dawnbeard" and #S.WhoWants(66).guild == 0, "one person however the name's spelt")
  S.Receive("Needy", "L:1:9:PRIEST:1:1:68", "PARTY", "Pip-Brightwater")
  w = S.WhoWants(68)
  assert(#w.group == 1 and w.group[1].name == "Pip Brightwater", "a group member with a surname is in the group")
  GetNormalizedRealmName = realRealm
  UnitName = realUnitName
  IsInGroup, GetNumGroupMembers, UnitExists = nil, nil, nil

  -- The tooltip: only on DungeonJournal's loot rows, listing who wants it.
  local lines = {}
  local tip = { GetOwner = function(self) return self.owner end, AddLine = function(_, text) lines[#lines + 1] = text end }
  local djRow = CreateFrame("Button")
  djRow.icon = djRow:CreateTexture()
  ForeverDungeonJournal_NS.UpdateFavouriteIndicator(djRow, 55)
  tip.owner = djRow
  for _, hook in ipairs(__tooltipHooks) do hook(tip, { id = 55 }) end
  assert(table.concat(lines, "|"):find("Wanted by") and table.concat(lines, "|"):find("Guild:.*Grim"), "the tooltip names guildmates")
  for k in pairs(lines) do lines[k] = nil end
  tip.owner = CreateFrame("Button")
  for _, hook in ipairs(__tooltipHooks) do hook(tip, { id = 55 }) end
  assert(#lines == 0, "other tooltips are left alone")

  -- Overlaps. Out of the group, only guildmates count; DungeonJournal's rows get a badge with the count.
  ef.__scripts.OnEvent(ef, "GROUP_ROSTER_UPDATE")
  __flush(5)
  local w55 = S.WhoWants(55)
  assert(w55.count == 1 and w55.guild[1].name == "Grim" and #w55.group == 0, "out of the group: only guildmates")
  ns.Wishlist.Toggle(55, "Fifty-five")
  local badge = djRow.needyBadge
  assert(badge and badge:IsShown() and badge.text:GetText() == 1, "a DungeonJournal row counts who else wants it")
  for k in pairs(lines) do lines[k] = nil end
  tip.owner = djRow
  for _, hook in ipairs(__tooltipHooks) do hook(tip, { id = 55 }) end
  assert(table.concat(lines, "|"):find("You and 1 other want this"), "its tooltip says you want it too")
  ns.settings.journalBadges = false
  ns.DungeonJournal.Refresh()
  assert(not badge:IsShown(), "badges can be turned off")
  ns.settings.journalBadges = true
  ns.settings.wantsFrom = "group"
  S.ScopeChanged()
  assert(S.WhoWants(55).count == 0 and not badge:IsShown(), "From: Group leaves guildmates out")
  ns.settings.wantsFrom = "guild"
  S.ScopeChanged()
  assert(badge:IsShown(), "and Group + guild brings them back")

  -- Test mode's pretend wishlists: two group members (one wanting your first item) and three guildmates,
  -- never saved.
  local saved = 0
  for _ in pairs(ns.db.shared) do saved = saved + 1 end
  SlashCmdList.NEEDY("test share")
  assert(S.HasFakes(), "test share adds pretend wishlists")
  local first = ns.Wishlist.List()[1].id
  assert(ns.Widgets.Overlap(S.WhoWants(first)) == "contested", "with one of yours contested")
  local nowSaved = 0
  for _ in pairs(ns.db.shared) do nowSaved = nowSaved + 1 end
  assert(nowSaved == saved, "pretend lists aren't saved")

  -- The Wishlist tab: Mine shows who else wants each item, tinting contested ones; Overlaps is just your
  -- items others want, your group's first; Everyone lists what others want, most wanted first, and adds to
  -- your list from there.
  ns.SettingsWindow.Show("wishlist")
  local panel = ns.WishlistPanel.panel
  local function tab(i) panel.tabs.Tabs[i].__scripts.OnClick(panel.tabs.Tabs[i]) end
  local function visible(pool)
    local out = {}
    for _, r in ipairs(pool) do if r:IsShown() then out[#out + 1] = r end end
    local function y(r) local pt = r.__points[#r.__points]; return pt[3] end
    table.sort(out, function(a, b) return y(a) > y(b) end)
    return out
  end
  assert(panel.view == "mine", "the tab opens on your own list")
  local contestedRow
  for _, r in ipairs(panel.rows) do
    if r:IsShown() and r.itemID == first then contestedRow = r end
  end
  assert(contestedRow and contestedRow.wanters:GetText():find("Group:") and contestedRow.__edge[2] == ns.Widgets.CONTESTED[2],
    "a contested item says who and goes orange")
  tab(2)
  assert(panel.view == "overlaps", "switches to Overlaps")
  local ov = visible(panel.rows)
  assert(#ov > 0 and #ov[1].who.group > 0, "overlaps: your group's first")
  for _, r in ipairs(ov) do assert(ns.Wishlist.Has(r.itemID) and r.who.count > 0, "only your items others want") end
  tab(3)
  assert(panel.view == "everyone", "switches to Everyone")
  local rows = visible(panel.rows)
  assert(#rows == #S.Wanted() and #rows > 0, "one row per item anyone wants")
  for i = 2, #rows do
    assert(#rows[i - 1].who.group >= #rows[i].who.group, "most wanted in your group first")
  end
  local other
  for _, r in ipairs(rows) do
    if not ns.Wishlist.Has(r.itemID) then other = r; break end
  end
  local otherID = other.itemID
  other.toggle.__scripts.OnClick(other.toggle)
  assert(ns.Wishlist.Has(otherID), "the heart adds an item to your list")
  ns.Wishlist.Toggle(otherID)

  -- People: each list, your group first, with how many of yours; a click narrows Everyone to that person.
  local hadHat = ns.Wishlist.Has(4242)
  if not hadHat then ns.Wishlist.Toggle(4242, "Shiny Hat") end
  -- Group only, so the guildmates from earlier stay out of the counts.
  ns.settings.wantsFrom = "group"
  S.SetFakes({
    { name = "Ana Bell", class = "MAGE", where = "group", items = { 4242, 9301 } },
    { name = "Bo Crane", class = "WARRIOR", where = "group", items = { 9301, 9302, 9303 } },
  })
  tab(4)
  local folks = visible(panel.people)
  assert(#folks == 2 and folks[1].person == "Ana Bell" and folks[2].person == "Bo Crane", "people, most of yours first")
  assert(folks[1].tag:IsShown() and folks[1].tag.text:GetText() == "1 of yours", "with how many of yours they want")
  assert(not folks[2].tag:IsShown() and folks[2].info:GetText():find("3 items"), "and how many they want")
  assert(not panel.sortMenu:IsShown(), "no sort for people")
  folks[2].__scripts.OnClick(folks[2])
  assert(panel.view == "everyone" and panel.person == "Bo Crane", "a click shows their list")
  assert(panel.chip:IsShown() and not panel.searchBox:IsShown() and panel.chip.text:GetText():find("Bo Crane"),
    "named where the search was")
  assert(#visible(panel.rows) == 3, "just their items")
  panel.chip.__scripts.OnClick(panel.chip)
  assert(panel.person == nil and panel.searchBox:IsShown() and #visible(panel.rows) == 4, "the x goes back to everyone")

  -- Search: item, boss or person.
  local function search(text)
    panel.searchBox:SetText(text)
    panel.searchBox.__scripts.OnTextChanged(panel.searchBox)
  end
  search("shiny")
  rows = visible(panel.rows)
  assert(#rows == 1 and rows[1].itemID == 4242, "search finds an item by name")
  search("Troll")
  assert(#visible(panel.rows) == 1, "or by boss")
  search("ana")
  assert(#visible(panel.rows) == 2, "or by who wants it")
  search("zzz")
  assert(#visible(panel.rows) == 0 and panel.empty:IsShown() and panel.empty:GetText() == "Nothing matches."
    and panel.clear:IsShown(), "nothing found: says so, with a way out")
  panel.clear.__scripts.OnClick(panel.clear)
  assert(panel.search == "" and #visible(panel.rows) == 4 and not panel.clear:IsShown(), "clear filters")

  -- The dungeon filter lists where this view's items drop, with counts.
  local function pick(button, text)
    button.__scripts.OnClick(button)
    local menu = ns.Widgets.Menu()
    assert(menu:IsShown(), "the dropdown opens")
    for i, item in ipairs(menu.items) do
      if item.text and item.text:find(text, 1, true) == 1 then
        menu.rows[i].__scripts.OnClick(menu.rows[i])
        return
      end
    end
    error("no menu entry " .. text)
  end
  pick(panel.dungeonMenu, "Deep Cave")
  assert(panel.dungeon == "Deep Cave" and #visible(panel.rows) == 1 and panel.dungeonMenu.Text:GetText() == "Deep Cave",
    "pick a dungeon: only what drops there")
  assert(not ns.Widgets.Menu():IsShown(), "the menu closes")
  pick(panel.dungeonMenu, "Other")
  assert(#visible(panel.rows) == 3, "Other: what DungeonJournal doesn't list")
  tab(4)
  folks = visible(panel.people)
  assert(#folks == 2 and folks[2].person == "Ana Bell" and not folks[2].tag:IsShown()
    and folks[2].info:GetText():find("1 item$"), "people count only what's in the dungeon picked")
  tab(3)
  pick(panel.dungeonMenu, "All dungeons")
  assert(panel.dungeon == nil and #visible(panel.rows) == 4, "and back to all")

  -- Sorted by dungeon: a section per dungeon, each folding away on a click.
  pick(panel.sortMenu, "By dungeon")
  local sections = visible(panel.sections)
  assert(#sections == 2 and sections[1].key == "Deep Cave" and sections[2].key == "Other"
    and sections[2].count:GetText() == 3, "a section per dungeon, in DungeonJournal's order")
  sections[2].__scripts.OnClick(sections[2])
  assert(#visible(panel.rows) == 1 and visible(panel.sections)[2]:IsShown(), "a click folds it away")
  sections[2].__scripts.OnClick(sections[2])
  assert(#visible(panel.rows) == 4, "and again opens it")
  pick(panel.sortMenu, "Most wanted")
  assert(#visible(panel.sections) == 0, "other sorts have no sections")
  if not hadHat then ns.Wishlist.Toggle(4242) end
  ns.settings.wantsFrom = "guild"
  S.ScopeChanged()
  SlashCmdList.NEEDY("test share")
  assert(not S.HasFakes(), "test share again takes them away")
  local ticked
  panel.guild.SetChecked = function(_, v) ticked = v end
  panel.guild.GetChecked = function() return ticked end
  panel.guild:Refresh()
  assert(panel.guild:GetChecked(), "Include guildmates is ticked by default")
  panel.guild:SetChecked(false)
  panel.guild.__scripts.OnClick(panel.guild)
  assert(ns.settings.wantsFrom == "group", "untick it and only your group counts")
  assert(#S.Wanted() == 0 and panel.empty:IsShown() and panel.empty:GetText():find("not in a group"),
    "Everyone's, From: Group, out of a group: says so")
  ns.settings.wantsFrom = "guild"
  S.ScopeChanged()
  panel.tabs.Tabs[1].__scripts.OnClick(panel.tabs.Tabs[1])
  ns.Wishlist.Toggle(55)
  __flush(10) -- the edits above go out before the next checks count messages

  -- /needy share reports; /needy share send says hello and sends at once, even straight after a send.
  S.Receive("Needy", "H:1", "GUILD", "Tester-Realm")
  SlashCmdList.NEEDY("share")
  for k in pairs(__sent) do __sent[k] = nil end
  SlashCmdList.NEEDY("share send")
  __flush(10)
  local now = sent("GUILD")
  assert(#now == 2 and now[1] == "H:1" and now[2]:match("^L:1:"), "share send: a hello and the list")
  SlashCmdList.NEEDY("share")

  S.Forget()
  ns.Wishlist.Clear()
  return #awards
end""")
try:
    n = run(ns)
    print(f"OK   smoke test ({n} awards in the simulated run)")
except Exception as e:  # noqa: BLE001
    print("FAIL smoke test:", e)
    sys.exit(1)
print("Smoke test passed")
