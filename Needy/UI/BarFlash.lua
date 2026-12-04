-- Optional (flashBars, off by default): a halo that breathes round a roll bar as it appears, for when the
-- bars are tucked away in a corner. It's the game's own loot toast glow, in the item's quality colour (gold
-- for the wishlist), drawn behind the bar so only the part outside it shows. The same halo, in red and
-- quicker, keeps going round a bar you haven't rolled on as it's about to time out (warnBars).
local _, ns = ...

local BarFlash = {}
ns.BarFlash = BarFlash

local GOLD = ns.Widgets.GOLD

local SPREAD = 22 -- how far the halo reaches past the bar's edge
local PULSE = 0.9 -- seconds each; slow enough to be a breath rather than a strobe
local PULSE_RISE = 0.22
local PULSES, WISH_PULSES = 2, 3
local STILL_TIME = 1.8 -- with animations off: one fade in, a hold and a fade out
local STILL_FADE = 0.3
local MAX_STEP = 0.1 -- so a frame hitch can't swallow the whole flash
local WARN_PULSE = 0.6
local WARN_COLOR = { 1, 0.2, 0.1 }

local function smooth(x)
	x = math.max(0, math.min(1, x))
	return x * x * (3 - 2 * x)
end

local function brightness(f)
	local t = f.elapsed
	if f.still then
		if f.duration == math.huge then return smooth(t / STILL_FADE) end -- a warning, held steady
		return smooth(t / STILL_FADE) * smooth((f.duration - t) / STILL_FADE)
	end
	local pulse = f.pulse
	local rise = pulse * PULSE_RISE / PULSE
	local p = t % pulse
	if p < rise then return smooth(p / rise) end
	return smooth((pulse - p) / (pulse - rise))
end

local function update(self, elapsed)
	self.elapsed = self.elapsed + math.min(elapsed, MAX_STEP)
	if self.elapsed >= self.duration then
		self:Hide()
	else
		self:SetAlpha(brightness(self))
	end
end

-- Returns a halo for `bar` with :Play(quality, wished), :Warn() and :Stop().
function BarFlash.Create(bar)
	-- A sibling just below the bar rather than a child, which would draw over it.
	local f = CreateFrame("Frame", nil, bar:GetParent())
	f:SetPoint("TOPLEFT", bar, "TOPLEFT", -SPREAD, SPREAD)
	f:SetPoint("BOTTOMRIGHT", bar, "BOTTOMRIGHT", SPREAD, -SPREAD)
	f:SetFrameLevel(math.max(0, bar:GetFrameLevel() - 1))
	f:EnableMouse(false)
	f:Hide()
	f.glow = f:CreateTexture(nil, "BACKGROUND")
	f.glow:SetAtlas("loottoast-glow")
	f.glow:SetBlendMode("ADD")
	f.glow:SetAllPoints()
	f:SetScript("OnUpdate", update)

	function f:Play(quality, wished)
		if wished then
			self.glow:SetVertexColor(GOLD[1], GOLD[2], GOLD[3])
		else
			self.glow:SetVertexColor(ns.QualityColor(quality))
		end
		self.elapsed, self.pulse = 0, PULSE
		self.still = not ns.settings.animations
		self.duration = self.still and STILL_TIME or PULSE * (wished and WISH_PULSES or PULSES)
		self:SetAlpha(0)
		self:Show()
	end

	-- Until stopped: quick red pulses, or a steady red glow with animations off.
	function f:Warn()
		self.glow:SetVertexColor(WARN_COLOR[1], WARN_COLOR[2], WARN_COLOR[3])
		self.elapsed, self.pulse, self.duration = 0, WARN_PULSE, math.huge
		self.still = not ns.settings.animations
		self:SetAlpha(0)
		self:Show()
	end

	function f:Stop()
		self:Hide()
	end

	return f
end
