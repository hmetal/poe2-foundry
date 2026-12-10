-- 在 Path of Building PoE2 的 HeadlessWrapper 里加载一份构筑 XML，输出关键面板数值（JSON）。
-- 由 pob_bridge.py 调用，工作目录必须是 PoB2 的 src/：
--   luajit pob_calc.lua <build.xml> [--all]
local xmlPath, dumpAll = arg[1], arg[2] == "--all"
local pobRoot = os.getenv("POB2_DIR")
package.path = package.path .. ";" .. pobRoot .. "/runtime/lua/?.lua;" .. pobRoot .. "/runtime/lua/?/init.lua"
local cp = os.getenv("P2F_LUA_CPATH")
if cp and cp ~= "" then package.cpath = package.cpath .. ";" .. cp end

-- PoB 源码以 "#@" 开头（其自带运行时会剥掉），标准 LuaJIT 需手动剥
local function strip_load(path)
	local f = io.open(path, "rb")
	if not f then return nil, path .. ": No such file" end
	local src = f:read("*a"); f:close()
	src = src:gsub("^#[^\n]*", "")
	return loadstring(src, "@" .. path)
end
loadfile = strip_load
dofile = function(p) local fn, e = strip_load(p); if not fn then error(e) end; return fn() end

-- 启动日志全部走 stderr，stdout 只留最终 JSON
local realPrint = print
print = function(...) io.stderr:write(table.concat({ ... }, "\t"), "\n") end

dofile("HeadlessWrapper.lua")
local json = require("dkjson")
local function fail(msg) realPrint(json.encode({ error = msg })); os.exit(1) end
if not build then fail("PoB2 启动失败，见 stderr") end

local f = io.open(xmlPath, "rb")
if not f then fail("找不到构筑文件 " .. tostring(xmlPath)) end
local xmlText = f:read("*a"); f:close()
local ok, err = pcall(loadBuildFromXML, xmlText, "p2f")
if not ok then fail("加载构筑失败: " .. tostring(err)) end

local out = build.calcsTab and build.calcsTab.mainOutput
if not out then fail("构筑没有产出计算结果") end

local KEYS = {
	"Life", "EnergyShield", "Mana", "Spirit", "Armour", "Evasion", "Ward",
	"Str", "Dex", "Int",
	"TotalDPS", "CombinedDPS", "FullDPS", "AverageDamage", "AverageHit", "Speed", "HitChance",
	"CritChance", "CritMultiplier", "AreaOfEffectRadius",
	"FireResist", "ColdResist", "LightningResist", "ChaosResist",
	"FireResistOverCap", "ColdResistOverCap", "LightningResistOverCap",
	"BlockChance", "MovementSpeedMod", "TotalEHP", "PhysicalMaximumHitTaken",
}
local stats = {}
if dumpAll then
	for k, v in pairs(out) do if type(v) == "number" then stats[k] = v end end
else
	for _, k in ipairs(KEYS) do if type(out[k]) == "number" then stats[k] = out[k] end end
end

local spec = build.spec
local mainSkill = build.calcsTab.mainEnv and build.calcsTab.mainEnv.player and build.calcsTab.mainEnv.player.mainSkill
local nodes = 0
if spec and spec.allocNodes then for _ in pairs(spec.allocNodes) do nodes = nodes + 1 end end
realPrint(json.encode({
	class = spec and spec.curClassName,
	ascendancy = spec and spec.curAscendClassName,
	level = build.characterLevel,
	main_skill = mainSkill and mainSkill.activeEffect and mainSkill.activeEffect.grantedEffect and mainSkill.activeEffect.grantedEffect.name,
	allocated_nodes = nodes,
	stats = stats,
}, { indent = false }))
