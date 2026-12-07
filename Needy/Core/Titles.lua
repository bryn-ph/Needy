-- End-of-run awards and stats. Pure data and maths over a session, no UI, so it's easy to tweak and to test
-- offline.
--
-- Awards should turn up in most runs without handing everyone a participation trophy:
--   * a "most" award goes to whoever has the most of something (`most`, a stats field, or `stat`, worked
--     out from them), if it clears `min` and, where set, is a big enough share of the items they saw (share)
--     or of the whole run (runShare). Players tied for it share it;
--   * an "exact" award is a rare moment (a roll of 100 or of 1) and can be shared. It only counts in runs
--     with at most maxRolls rolls: across a whole raid somebody nearly always rolls a 100;
--   * each player gets at most one award, their most impressive, and a run shows at most MAX_AWARDS.
-- Tuned so a typical five-player dungeon run shows two to four.
local _, ns = ...

local Titles = {}
ns.Titles = Titles

local MAX_AWARDS = 6
local EXACT_SCORE = 2 -- how a rare roll ranks against "most" awards (which score value / min)

local function icon(name)
	return "Interface\\Icons\\" .. name
end

local function average(s)
	return s.rollCount > 0 and s.rollSum / s.rollCount or nil
end

-- Wins against even odds (see countLuck), for players who had a chance at something.
local function luck(s)
	if s.contests == 0 then return nil end
	return s.contestWins - s.expected
end

local function oddsText(s)
	return ("Won %d, when the odds said %.1f"):format(s.contestWins, s.expected)
end

Titles.List = {
	{
		key = "hoarder", title = "Loot Hoarder", icon = icon("INV_Misc_Bag_08"),
		most = "needs", min = 3, share = 0.5,
		text = function(v, s) return ("Needed %d of %d items"):format(v, s.drops) end,
	},
	{
		key = "golden", title = "Golden Hands", icon = icon("INV_Misc_Coin_02"),
		most = "wins", min = 3, runShare = 0.25,
		text = function(v) return ("Walked away with %d items"):format(v) end,
	},
	{
		key = "unlucky", title = "Unlucky", icon = icon("Spell_Shadow_GatherShadows"),
		most = "losses", min = 4, qualify = function(s) return s.wins == 0 end,
		text = function(v) return ("Rolled %d times and won nothing"):format(v) end,
	},
	{
		key = "saint", title = "The Saint", icon = icon("Spell_Holy_HolyBolt"),
		most = "passes", min = 3, share = 0.55,
		text = function(v, s) return ("Passed on %d of %d items"):format(v, s.drops) end,
	},
	{
		key = "goblin", title = "Greedy Goblin", icon = icon("INV_Misc_Coin_01"),
		most = "greeds", min = 4, share = 0.65,
		text = function(v, s) return ("Greeded %d of %d items"):format(v, s.drops) end,
	},
	{
		key = "bridesmaid", title = "Always the Bridesmaid", icon = icon("INV_Misc_Flower_02"),
		most = "seconds", min = 3,
		text = function(v) return ("Came second %d times"):format(v) end,
	},
	{
		key = "asleep", title = "Asleep at the Wheel", icon = icon("Spell_Nature_Sleep"),
		most = "noRolls", min = 2, share = 0.25,
		text = function(v, s) return ("Let %d of %d rolls time out"):format(v, s.drops) end,
	},
	{
		key = "lucky", title = "Lucky Charm", icon = icon("INV_Jewelry_Talisman_07"),
		stat = luck, min = 1.5,
		text = function(_, s) return oddsText(s) end,
	},
	{
		key = "cursed", title = "Cursed", icon = icon("Spell_Shadow_CurseOfSargeras"),
		stat = function(s) local l = luck(s); return l and -l end, min = 1.5,
		text = function(_, s) return oddsText(s) end,
	},
	{
		key = "highroller", title = "High Roller", icon = icon("Spell_Holy_PowerInfusion"),
		stat = function(s) return s.rollCount >= 3 and average(s) or nil end, min = 72,
		text = function(_, s) return ("Averaged %d over %d rolls"):format(math.floor(average(s) + 0.5), s.rollCount) end,
	},
	{
		key = "rockbottom", title = "Rock Bottom", icon = icon("INV_Misc_Bone_HumanSkull_01"),
		stat = function(s) return s.rollCount >= 3 and 100 - average(s) or nil end, min = 72,
		text = function(_, s) return ("Averaged %d over %d rolls"):format(math.floor(average(s) + 0.5), s.rollCount) end,
	},
	{
		key = "average", title = "Perfectly Average", icon = icon("INV_Misc_Note_01"),
		stat = function(s) return s.rollCount >= 5 and 50 - math.abs(average(s) - 50) or nil end, min = 49,
		text = function(_, s) return ("Averaged %d over %d rolls"):format(math.floor(average(s) + 0.5), s.rollCount) end,
	},
	{
		key = "natural100", title = "Natural 100", icon = icon("INV_Misc_Dice_01"),
		exact = "high", equals = 100, maxRolls = 80,
		text = function() return "Rolled a perfect 100" end,
	},
	{
		key = "critfail", title = "Critical Fail", icon = icon("INV_Misc_Dice_02"),
		exact = "low", equals = 1, maxRolls = 80,
		text = function() return "Rolled a 1" end,
	},
}

local function newStats(class)
	return {
		class = class, drops = 0,
		needs = 0, greeds = 0, passes = 0, noRolls = 0,
		wins = 0, losses = 0, seconds = 0,
		rollCount = 0, rollSum = 0, high = nil, low = nil,
		contests = 0, contestWins = 0, expected = 0, -- for luck
	}
end

local CHOICE_FIELD = { need = "needs", greed = "greeds", pass = "passes", none = "noRolls" }

-- Luck is wins against expected wins. Everyone in the bracket that took the item (main-spec need, off-spec
-- need, or greed) had an equal chance, so each expected 1/n of it; anyone in a lower bracket had no chance.
local function countLuck(drop, stats)
	local rolls = drop.rolls or {}
	local won = drop.winner and rolls[drop.winner]
	if not won or not ns.IsRollChoice(won.choice) then return end
	local bracket = {}
	for name, r in pairs(rolls) do
		if r.choice == won.choice and not r.offSpec == not won.offSpec then
			table.insert(bracket, name)
		end
	end
	for _, name in ipairs(bracket) do
		local s = stats[name]
		s.contests = s.contests + 1
		s.expected = s.expected + 1 / #bracket
		if name == drop.winner then s.contestWins = s.contestWins + 1 end
	end
end

-- Items won above (+) or below (-) what even odds would give, or nil for someone who was never in with a chance.
function Titles.Luck(s)
	return luck(s)
end

function Titles.IsResolved(drop)
	return drop.winner ~= nil or drop.allPassed == true
end

-- Per-player numbers for a session, plus the number of finished drops. Only resolved drops count, so a
-- run that ends mid-roll doesn't count rolls still in progress as timed out.
function Titles.Stats(session)
	local stats, resolved = {}, 0
	for _, drop in ipairs(session.drops or {}) do
		if Titles.IsResolved(drop) then
			resolved = resolved + 1
			local ranked = {}
			for name, r in pairs(drop.rolls or {}) do
				local s = stats[name]
				if not s then
					s = newStats(r.class)
					stats[name] = s
				end
				s.class = s.class or r.class
				s.isSelf = s.isSelf or ns.IsMe(name, r)
				s.drops = s.drops + 1
				local field = CHOICE_FIELD[r.choice] or "noRolls"
				s[field] = s[field] + 1
				if ns.IsRollChoice(r.choice) then
					if name ~= drop.winner then
						s.losses = s.losses + 1
					end
					if type(r.roll) == "number" then
						s.rollCount = s.rollCount + 1
						s.rollSum = s.rollSum + r.roll
						s.high = math.max(s.high or r.roll, r.roll)
						s.low = math.min(s.low or r.roll, r.roll)
						table.insert(ranked, { name = name, tier = ns.CHOICE_TIER[r.choice], roll = r.roll })
					end
				end
			end
			if drop.winner then
				local w = stats[drop.winner]
				if not w then
					w = newStats(drop.winnerClass)
					stats[drop.winner] = w
				end
				w.wins = w.wins + 1
			end
			countLuck(drop, stats)
			table.sort(ranked, function(a, b)
				if a.tier ~= b.tier then return a.tier > b.tier end
				return a.roll > b.roll
			end)
			if drop.winner and ranked[1] and ranked[1].name == drop.winner and ranked[2] then
				local s = stats[ranked[2].name]
				s.seconds = s.seconds + 1
			end
		end
	end
	return stats, resolved
end

-- The whole run's numbers, for the Stats page, and the per-player ones they're added up from.
function Titles.Totals(session)
	local stats, resolved = Titles.Stats(session)
	local t = {
		items = resolved, unfinished = #(session.drops or {}) - resolved,
		needWins = 0, greedWins = 0, allPassed = 0, rolls = 0,
	}
	for _, drop in ipairs(session.drops or {}) do
		if drop.winner then
			local r = drop.rolls and drop.rolls[drop.winner]
			if r and r.choice == "need" then
				t.needWins = t.needWins + 1
			elseif r and r.choice == "greed" then
				t.greedWins = t.greedWins + 1
			end
		elseif drop.allPassed then
			t.allPassed = t.allPassed + 1
		end
	end
	local count, sum = 0, 0
	for _, s in pairs(stats) do
		t.rolls = t.rolls + s.needs + s.greeds -- every roll made, even if we never saw its number
		count, sum = count + s.rollCount, sum + s.rollSum
		if s.high then
			t.high = math.max(t.high or s.high, s.high)
			t.low = math.min(t.low or s.low, s.low)
		end
	end
	if count > 0 then t.average = sum / count end
	return t, stats
end

-- Everyone who qualifies for `def`, best first, as { { name, value }, ... }, and how impressive the best is.
local function candidates(def, stats, resolved)
	local out = {}
	if def.exact then
		local rolls = 0
		for _, s in pairs(stats) do rolls = rolls + s.rollCount end
		if def.maxRolls and rolls > def.maxRolls then return out, 0 end
		for name, s in pairs(stats) do
			if s[def.exact] == def.equals then table.insert(out, { name = name, value = def.equals }) end
		end
		return out, EXACT_SCORE
	end
	for name, s in pairs(stats) do
		local v
		if def.stat then v = def.stat(s) else v = s[def.most] end
		if type(v) == "number" and v >= def.min
			and not (def.share and v < def.share * s.drops)
			and not (def.runShare and v < def.runShare * resolved)
			and not (def.qualify and not def.qualify(s)) then
			table.insert(out, { name = name, value = v })
		end
	end
	table.sort(out, function(a, b)
		if a.value ~= b.value then return a.value > b.value end
		return a.name < b.name
	end)
	return out, out[1] and out[1].value / def.min or 0
end

-- Returns a list of awards: { key, title, icon, text, players = { { name, class, isSelf }, ... } }, most
-- impressive first, and the per-player stats.
function Titles.Compute(session)
	local stats, resolved = Titles.Stats(session)
	local found = {}
	for i, def in ipairs(Titles.List) do
		local ranked, score = candidates(def, stats, resolved)
		if #ranked > 0 then
			table.insert(found, { def = def, ranked = ranked, score = score, order = i })
		end
	end
	table.sort(found, function(a, b)
		if a.score ~= b.score then return a.score > b.score end
		return a.order < b.order
	end)

	local awards, taken = {}, {}
	for _, f in ipairs(found) do
		if #awards >= MAX_AWARDS then break end
		-- Its best players (all of them, if they're tied) who don't have an award yet.
		local players, value = {}, nil
		for _, c in ipairs(f.ranked) do
			if value == nil then value = c.value end
			if c.value ~= value then break end
			if not taken[c.name] then
				local s = stats[c.name]
				table.insert(players, { name = c.name, class = s.class, isSelf = s.isSelf })
			end
		end
		if #players > 0 then
			for _, p in ipairs(players) do taken[p.name] = true end
			table.insert(awards, {
				key = f.def.key, title = f.def.title, icon = f.def.icon, players = players,
				text = f.def.text(value, stats[players[1].name]),
			})
		end
	end
	return awards, stats
end
