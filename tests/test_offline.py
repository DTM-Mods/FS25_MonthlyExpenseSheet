"""Offline tests of FS25_MonthlyExpenseSheet: loads the mod's real Lua (in modDesc.xml order) into Lua 5.1
(lupa) with small stubs for the game engine, then drives the records, the multiplayer events and the sheet.

Usage: python tests/test_offline.py        (needs: pip install lupa)
Prints one line per test and a summary; exit code 0 = all passed.
Every check message starts with the IDs of the requirements it tests (docs/specs, e.g. "REC-032 merged amount").
Every test gets its own Lua state, so tests don't depend on each other."""
import copy
import os
import re
import struct
import sys
import traceback
import xml.etree.ElementTree as ET

import lupa.lua51 as lua51

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD_DESC = ET.parse(os.path.join(PROJ, "modDesc.xml")).getroot()
SCRIPTS = [e.get("filename") for e in MOD_DESC.iter("sourceFile")]
ACTIONS = [e.get("name") for e in MOD_DESC.iter("action")]
TEXTS = {e.get("name"): e.findtext("en") for e in MOD_DESC.find("l10n").iter("text")}
# a few of the game's own texts
GAME_TEXTS = {"finance_wagePayment": "Wages", "finance_purchaseFuel": "Fuel", "finance_other": "Other",
              "finance_soldProducts": "Sold Products", "finance_propertyIncome": "Property Income",
              "finance_soldAnimals": "Sold Animals"}
# GIANTS' Lua knows `continue`; same replacement as .github/ci/fs25_mod.py (keeps the line numbers)
CONTINUE_RE = re.compile(r"(?<![\w.:'\"])continue(?![\w])")


def read_script(rel):
    src = open(os.path.join(PROJ, rel), "rb").read().decode("utf-8")
    return CONTINUE_RE.sub("do end", src)


# ---------------------------------------------------------------- engine stubs (Lua side)
ENGINE = r"""
T = {addMoneyCalls = {}, saveCalls = 0, eventClasses = {}, listeners = {}, events = {}, context = "PLAYER",
     cursor = false, log = {}, texts = {}, rects = 0, rectList = {}, bold = false, align = 0, color = {1, 1, 1, 1},
     hidden = {}}

print = function(...) table.insert(T.log, table.concat({...}, " ")) end      -- the mod's log lines
g_currentModName = "FS25_MonthlyExpenseSheet"
g_currentModDirectory = "C:/mods/FS25_MonthlyExpenseSheet/"
Utils = {
    prependedFunction = function(old, new) return function(...) new(...) return old(...) end end,
    appendedFunction = function(old, new) return function(...) old(...) new(...) end end,
    getNoNil = function(v, d) if v == nil then return d end return v end
}
function addModEventListener(l) table.insert(T.listeners, l) end

-- money
MoneyType = {
    OTHER = {statistic = "other", title = "finance_other"},
    WAGES = {statistic = "wagePayment", title = "finance_wagePayment"},
    FUEL = {statistic = "purchaseFuel", title = "finance_purchaseFuel"},
    SOLD_PRODUCTS = {statistic = "soldProducts", title = "finance_soldProducts"},
    SOLD_ANIMALS = {statistic = "soldAnimals", title = "finance_soldAnimals"},
    PROPERTY_INCOME = {statistic = "propertyIncome", title = "finance_propertyIncome"}
}
FarmManager = {SPECTATOR_FARM_ID = 0, FARM_ID_SEND_NUM_BITS = 4}
g_farmManager = {
    farms = {[0] = {farmId = 0, name = "Spectator", money = 0}, [1] = {farmId = 1, name = "Farm One", money = 100000},
             [2] = {farmId = 2, name = "Farm Two", money = 50000}},
    userFarms = {},
    getFarms = function(self) return self.farms end,
    getFarmById = function(self, id) return self.farms[id] end,
    getFarmByUserId = function(self, userId) return self.farms[self.userFarms[userId] or -1] end
}
FSBaseMission = {}
function FSBaseMission.addMoney(mission, amount, farmId, moneyType, addChange, forceShowChange)
    table.insert(T.addMoneyCalls, {mission = mission, amount = amount, farmId = farmId, moneyType = moneyType})
    local farm = g_farmManager:getFarmById(farmId)
    if farm ~= nil and amount ~= nil then farm.money = farm.money + amount end
    return "addMoney result"
end
FSCareerMissionInfo = {saveToXMLFile = function(self) T.saveCalls = T.saveCalls + 1 end}

g_currentMission = setmetatable({
    environment = {currentYear = 13, currentPeriod = 8, currentDayInPeriod = 1, dayTime = 0},
    playerFarmId = 1,
    getFarmId = function(self) return self.playerFarmId end,
    hud = {shown = {}, showMoneyChange = function(self, moneyType, text) table.insert(self.shown, text or "") end},
    placeableSystem = {placeables = {}},
    animalSystem = {types = {{name = "GOAT", groupTitle = "Goats"}, {name = "COW"}}},
    missionInfo = setmetatable({savegameDirectory = "C:/savegame1"}, {__index = FSCareerMissionInfo}),
    userManager = {getUserIdByConnection = function(self, connection) return connection.userId end}
}, {__index = FSBaseMission})
g_fillTypeManager = {
    fillTypes = {[2] = {title = "Wheat"}, [3] = {title = "Flour"}, [4] = {title = "Bread"}, [5] = {title = "Cake"}},
    getFillTypeByIndex = function(self, index) return self.fillTypes[index] end
}
g_modManager = {
    mods = {{modName = "FS25_MonthlyExpenseSheet", title = "Self", modDir = "C:/mods/FS25_MonthlyExpenseSheet/"},
            {modName = "FS25_Delivery", title = "Delivery Mod", modDir = "C:/mods/FS25_Delivery/"}},
    getActiveMods = function(self) return self.mods end
}

-- classes the mod wraps
SellingStation = {}
function SellingStation.sellFillType(station, farmId, fillDelta, fillTypeIndex, extra)
    station.extra = extra
    g_currentMission:addMoney(fillDelta * 2, farmId, MoneyType.SOLD_PRODUCTS, true)
    return "sold", fillDelta * 2
end
PlaceableIncomePerHour = {}
function PlaceableIncomePerHour.onHourChanged(placeable)
    if placeable.broken then error("broken placeable") end
    g_currentMission:addMoney(placeable.income, placeable:getOwnerFarmId(), MoneyType.PROPERTY_INCOME, true)
    return "hour done"
end
ProductionPoint = {MAX_PRODUCTIONS = 3}
function ProductionPoint.new() return {} end
function ProductionPoint.staticHelper(n) return n * 2 end
function ProductionPoint.directSell(point, amount)
    g_currentMission:addMoney(amount, point.farmId, MoneyType.SOLD_PRODUCTS, true)
    return "done", amount
end
function ProductionPoint.outer(point, inner, amount)
    ProductionPoint.directSell(inner, amount)
    g_currentMission:addMoney(amount, point.farmId, MoneyType.SOLD_PRODUCTS, true)
end
AnimalSellEvent = {run = function(event, connection)
    g_currentMission:addMoney(event.price, event.farmId, MoneyType.SOLD_ANIMALS, true, true)
    return "animals sold"
end}
T.orig = {addMoney = FSBaseMission.addMoney, sellFillType = SellingStation.sellFillType,
          onHourChanged = PlaceableIncomePerHour.onHourChanged, save = FSCareerMissionInfo.saveToXMLFile,
          ppNew = ProductionPoint.new, ppDirectSell = ProductionPoint.directSell, animalRun = AnimalSellEvent.run}

-- network
function Class(class, base)
    if base ~= nil then setmetatable(class, {__index = base}) end
    return {__index = class}
end
Event = {new = function(mt) return setmetatable({}, mt) end}
function InitEventClass(class, name) T.eventClasses[name] = class end
function T_connection(isServer, userId)
    return {isServer = isServer, userId = userId, sent = {},
            getIsServer = function(self) return self.isServer end,
            sendEvent = function(self, event) table.insert(self.sent, event) end}
end
T.serverConnection = T_connection(true)
g_client = {getServerConnection = function() return T.serverConnection end}

-- texts
g_i18n = {
    modEnvironments = {FS25_Trading = {texts = {uwm_finance_expense = "Trading expense"}}},
    getText = function(self, key) local v = T_TEXTS[key]; if v == nil then error("missing text " .. tostring(key), 2) end; return v end,
    hasText = function(self, key) return T_TEXTS[key] ~= nil end,
    formatMoney = function(self, value) return string.format("$%d", value) end,
    formatPeriod = function(self, period, short)
        local name = ({"March", "April", "May", "June", "July", "August", "September", "October", "November",
                       "December", "January", "February"})[period]
        return short and name:sub(1, 3) or name
    end
}

-- input and drawing
RenderText = {ALIGN_LEFT = 0, ALIGN_CENTER = 1, ALIGN_RIGHT = 2}
Input = {MOUSE_BUTTON_LEFT = 1, MOUSE_BUTTON_WHEEL_UP = 4, MOUSE_BUTTON_WHEEL_DOWN = 5}
InputAction = {MENU_BACK = "MENU_BACK", MENU_PAGE_PREV = "PREV", MENU_PAGE_NEXT = "NEXT", MENU_AXIS_UP_DOWN = "UD",
               MENU_AXIS_LEFT_RIGHT = "LR"}
for name in T_ACTIONS:gmatch("%S+") do InputAction[name] = name end
PlayerInputComponent = {registerGlobalPlayerActionEvents = function(self) T.playerEventsRegistered = true end}
g_gui = {visible = false, getIsGuiVisible = function(self) return self.visible end}
g_inputBinding = {
    setContext = function(self, name) T.context = name; T.events[name] = {} end,
    revertContext = function(self) T.context = "PLAYER" end,
    setShowMouseCursor = function(self, show) T.cursor = show end,
    registerActionEvent = function(self, action, target, callback)
        T.events[T.context] = T.events[T.context] or {}
        T.events[T.context][action] = {target = target, callback = callback}
        return true, T.context .. ":" .. action
    end,
    setActionEventTextVisibility = function(self, eventId, visible) T.hidden[eventId] = (visible == false) end
}
function drawFilledRect(x, y, w, h, r, g, b, a)
    T.rects = T.rects + 1
    table.insert(T.rectList, {x = x, y = y, w = w, h = h, r = r, g = g, b = b, a = a})
end
function setTextBold(bold) T.bold = bold end
function setTextAlignment(align) T.align = align end
function setTextColor(r, g, b, a) T.color = {r, g, b, a} end
function renderText(x, y, size, text)
    assert(type(text) == "string", "renderText without a string")
    table.insert(T.texts, {x = x, y = y, text = text, bold = T.bold, align = T.align, color = T.color})
end
function getTextWidth(size, text) return size * #text * 0.5 end

-- test helpers -------------------------------------------------------------------------------------
function eq(actual, expected, what)
    if actual ~= expected then
        error(string.format("%s: expected %s, got %s", what or "value", tostring(expected), tostring(actual)), 2)
    end
end
function T_listener() return T.listeners[1] end
function T_at(year, period, day, hour, minute)
    local e = g_currentMission.environment
    e.currentYear, e.currentPeriod, e.currentDayInPeriod, e.dayTime = year, period, day, (hour * 60 + minute) * 60000
end
function T_money(amount, farmId, moneyType) return g_currentMission:addMoney(amount, farmId or 1, moneyType, true) end
-- the recorded type, nil when there is none
function T_type(farmId, monthKey, statistic, title, isIncome)
    local month = (MonthlyExpenseSheet.farms[farmId] or {})[monthKey]
    return month ~= nil and month.types[statistic .. "|" .. title .. (isIncome and "+" or "-")] or nil
end
function T_count(tbl) local n = 0; for _ in pairs(tbl) do n = n + 1 end; return n end
-- all records as text, in a fixed order
function T_dump(months)
    local out, monthKeys = {}, {}
    for key in pairs(months) do table.insert(monthKeys, key) end
    table.sort(monthKeys)
    for _, key in ipairs(monthKeys) do
        local month, typeKeys = months[key], {}
        table.insert(out, string.format("M %d %d %d", key, month.year, month.period))
        for typeKey in pairs(month.types) do table.insert(typeKeys, typeKey) end
        table.sort(typeKeys)
        for _, typeKey in ipairs(typeKeys) do
            local t = month.types[typeKey]
            table.insert(out, string.format("T %s|%s|%s|%s|%s|%.3f|%d", typeKey, t.key, t.statistic, t.title,
                tostring(t.isIncome), t.amount, t.count))
        end
        for _, e in ipairs(month.entries) do
            table.insert(out, string.format("E %s|%d|%d|%d|%.3f|%d", e.typeKey, e.day, e.hour, e.minute, e.amount, e.count))
        end
    end
    return table.concat(out, "\n")
end
-- the sheet: draw it and look at the texts
function T_draw() T.texts = {}; T.rects = 0; T.rectList = {}; T_listener():draw(); return #T.texts end
-- every drawn text equal to text, in drawing order
function T_findAll(text)
    local found = {}
    for _, t in ipairs(T.texts) do if t.text == text then table.insert(found, t) end end
    return found
end
-- the red part of a color: 1 orange (expense), 0.55 green (income / good), 0.9 red (bad), 0.08 dark, 0.92 text, 0.59 dim
function T_red(t) return math.floor(t.color[1] * 100 + 0.5) / 100 end
-- scroll bars and their thumbs: rects 4 reference pixels wide (1920 x 1080 layout) and at least 30 high
function T_scrollBars()
    local n = 0
    for _, r in ipairs(T.rectList) do
        if math.abs(r.w - 4 / 1920) < 1e-9 and r.h >= 30 / 1080 - 1e-9 then n = n + 1 end
    end
    return n
end
function T_find(text)
    for _, t in ipairs(T.texts) do if t.text == text then return t end end
    return nil
end
function T_has(text) return T_find(text) ~= nil end
function T_starting(prefix)
    for _, t in ipairs(T.texts) do if t.text:sub(1, #prefix) == prefix then return t.text end end
    return nil
end
function T_heading() T_draw(); return T_starting("MARCH") or T_starting("APRIL") or T_starting("MAY  ") or T_starting("JUNE")
    or T_starting("JULY") or T_starting("AUGUST") or T_starting("SEPTEMBER") or T_starting("OCTOBER")
    or T_starting("NOVEMBER") or T_starting("DECEMBER") or T_starting("JANUARY") or T_starting("FEBRUARY") end
function T_details() T_draw(); return T_starting("DETAILS: ") end
function T_press(action, value)
    local event = (T.events[T.context] or {})[action]
    if event == nil then error("action " .. tostring(action) .. " is not registered in context " .. T.context, 2) end
    event.callback(event.target, action, value or 1)
end
function T_click(text, button)
    local t = T_find(text)
    if t == nil then error("text not drawn: " .. text, 2) end
    T_listener():mouseEvent(t.x, t.y, true, false, button or Input.MOUSE_BUTTON_LEFT)
end
"""


# ---------------------------------------------------------------- one Lua state with the mod loaded
class Mod:
    def __init__(self, server=True, pre="", load_map=True):
        self.lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        self.stream = []        # fake network stream: (kind, value) in the order written
        self.xml = {}           # open XML handles
        self.disk = {}          # saved XML files, path -> root element
        self.next_handle = 1
        g = self.lua.globals()
        g.T_TEXTS = self.lua.table_from({**TEXTS, **GAME_TEXTS})
        g.T_ACTIONS = " ".join(ACTIONS)
        self._stream_stubs(g)
        self._xml_stubs(g)
        self.lua.execute(ENGINE)
        self.lua.execute("g_server = %s" % ("{}" if server else "nil"))
        if pre:
            self.lua.execute(pre)
        for rel in SCRIPTS:
            self.lua.execute("local src, name = ...; assert(loadstring(src, name))()", read_script(rel), "@" + rel)
        if load_map:
            self.lua.execute('T_listener():loadMap("map.i3d")')

    def run(self, code):
        self.lua.execute(code)

    def ev(self, expr):
        return self.lua.eval(expr)

    # network stream: every read must match the kind (and bit count) that was written at that place
    def _stream_stubs(self, g):
        def writer(kind, check):
            def write(stream_id, value, bits=None):
                self.stream.append((kind, bits, check(value, bits)))
            return write

        def reader(kind):
            def read(stream_id, bits=None):
                assert self.stream, "read %s past the end of the stream" % kind
                k, b, v = self.stream.pop(0)
                assert (k, b) == (kind, bits), "read %s/%s but %s/%s was written" % (kind, bits, k, b)
                return v
            return read

        def uint(default_bits):
            def check(value, bits):
                bits = bits or default_bits
                assert value is not None and float(value).is_integer() and 0 <= value < 2 ** bits, \
                    "%r does not fit an unsigned %d bit integer" % (value, bits)
                return int(value)
            return check

        def int32(value, bits):
            assert value is not None and float(value).is_integer() and -2 ** 31 <= value < 2 ** 31, value
            return int(value)

        def float32(value, bits):
            return struct.unpack("f", struct.pack("f", value))[0]

        def string(value, bits):
            assert isinstance(value, str), "streamWriteString with %r" % (value,)
            return value

        def boolean(value, bits):
            assert isinstance(value, bool), "streamWriteBool with %r" % (value,)
            return value

        for name, kind, check in (("UIntN", "uintN", uint(0)), ("UInt8", "u8", uint(8)), ("UInt16", "u16", uint(16)),
                                  ("Int32", "i32", int32), ("Float32", "f32", float32), ("String", "str", string),
                                  ("Bool", "bool", boolean)):
            g["streamWrite" + name] = writer(kind, check)
            g["streamRead" + name] = reader(kind)

    # XML files: elements kept in memory, "saved" into self.disk
    def _xml_stubs(self, g):
        def parts(key):
            path, _, attr = key.partition("#")
            out = []
            for p in path.split("."):
                m = re.match(r"(\w+)\((\d+)\)$", p)
                out.append((m.group(1), int(m.group(2))) if m else (p, 0))
            return out, attr or None

        def find(handle, key, create=False):
            path, attr = parts(key)
            node = self.xml[handle][0]
            assert path[0][0] == node.tag, key
            for tag, index in path[1:]:
                children = [c for c in node if c.tag == tag]
                while create and len(children) <= index:
                    children.append(ET.SubElement(node, tag))
                if index >= len(children):
                    return None, attr
                node = children[index]
            return node, attr

        def get(handle, key):
            node, attr = find(handle, key)
            return None if node is None else node.get(attr)

        def setter(convert):
            def set_value(handle, key, value):
                assert value is not None, "nil written to " + key
                node, attr = find(handle, key, create=True)
                node.set(attr, convert(value))
            return set_value

        def as_int(value):
            assert float(value).is_integer(), "setXMLInt with %r" % (value,)
            return str(int(value))

        def as_str(value):
            assert isinstance(value, str), "setXMLString with %r" % (value,)
            return value

        def create(name, path, root):
            self.next_handle += 1
            self.xml[self.next_handle] = (ET.Element(root), path)
            return self.next_handle

        def load(name, path):
            if path not in self.disk:
                return 0
            self.next_handle += 1
            self.xml[self.next_handle] = (copy.deepcopy(self.disk[path]), path)
            return self.next_handle

        def save(handle):
            root, path = self.xml[handle]
            self.disk[path] = copy.deepcopy(root)

        def has(handle, key):
            node, attr = find(handle, key)
            return node is not None and (attr is None or node.get(attr) is not None)

        g.createXMLFile, g.loadXMLFile, g.saveXMLFile = create, load, save
        g.delete = lambda handle: self.xml.pop(handle)
        g.fileExists = lambda path: path in self.disk
        g.hasXMLProperty = has
        g.setXMLInt, g.setXMLFloat, g.setXMLString = setter(as_int), setter(repr), setter(as_str)
        g.setXMLBool = setter(lambda v: "true" if v else "false")
        g.getXMLString = get
        g.getXMLInt = lambda h, k: None if get(h, k) is None else int(get(h, k))
        g.getXMLFloat = lambda h, k: None if get(h, k) is None else float(get(h, k))
        g.getXMLBool = lambda h, k: None if get(h, k) is None else get(h, k) == "true"


TESTS = []


def test(func):
    TESTS.append(func)
    return func


# ================================================================ 1. loading and hooks
@test
def load_scripts_and_hooks_register():
    """all scripts from modDesc.xml load, the listener and every hook are in place, the game's functions still run"""
    assert SCRIPTS == ["scripts/MonthlyExpenseSheet.lua", "scripts/MonthlyExpenseSheetEvents.lua",
                       "scripts/MonthlyExpenseSheetDisplay.lua"], "MOD-011 script order: %s" % SCRIPTS
    m = Mod()
    m.run(r"""
    eq(#T.listeners, 1, "MOD-011 mod event listeners"); eq(T_listener(), MonthlyExpenseSheet, "listener")
    eq(T.eventClasses.MESRequestEvent, MESRequestEvent, "MOD-011 InitEventClass request")
    eq(T.eventClasses.MESDataEvent, MESDataEvent, "MOD-011 InitEventClass data")
    for _, name in ipairs({"loadMap", "deleteMap", "update", "draw", "mouseEvent"}) do
        eq(type(MonthlyExpenseSheet[name]), "function", "MOD-011 listener function " .. name)
    end
    assert(FSBaseMission.addMoney ~= T.orig.addMoney, "addMoney is not hooked")
    assert(SellingStation.sellFillType ~= T.orig.sellFillType, "sellFillType is not hooked")
    assert(PlaceableIncomePerHour.onHourChanged ~= T.orig.onHourChanged, "onHourChanged is not hooked")
    assert(FSCareerMissionInfo.saveToXMLFile ~= T.orig.save, "saveToXMLFile is not hooked")
    assert(AnimalSellEvent.run ~= T.orig.animalRun, "AnimalSellEvent.run is not hooked")
    assert(ProductionPoint.directSell ~= T.orig.ppDirectSell, "ProductionPoint functions are not wrapped")
    eq(ProductionPoint.new, T.orig.ppNew, "CAT-052 ProductionPoint.new must stay as it is")
    eq(ProductionPoint.MAX_PRODUCTIONS, 3, "CAT-052 ProductionPoint constant")
    eq(ProductionPoint.staticHelper(5), 10, "CAT-052 ProductionPoint function called without a point")

    -- the game's addMoney still gets its own arguments and its result comes back
    local result = g_currentMission:addMoney(-50, 1, MoneyType.FUEL, true)
    eq(result, "addMoney result", "REC-010 addMoney result")
    eq(#T.addMoneyCalls, 1, "REC-010 calls of the game's addMoney")
    local call = T.addMoneyCalls[1]
    eq(call.mission, g_currentMission, "REC-010 mission"); eq(call.amount, -50, "REC-010 amount"); eq(call.farmId, 1, "REC-010 farm")
    eq(call.moneyType, MoneyType.FUEL, "REC-010 money type")
    eq(g_farmManager.farms[1].money, 99950, "farm money")
    assert(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false) ~= nil, "REC-010 CAT-010 the charge was not recorded")

    -- the key binding is registered together with the player's own
    PlayerInputComponent.registerGlobalPlayerActionEvents({})
    assert(T.playerEventsRegistered, "the game's registerGlobalPlayerActionEvents no longer runs")
    assert(T.events.PLAYER.MES_TOGGLE_SHEET ~= nil, "SHEET-010 MES_TOGGLE_SHEET is not registered")
    """)


@test
def load_without_optional_game_parts():
    """classes and fields the code checks for can be missing: no Lua error anywhere in a whole session"""
    m = Mod(pre=r"""
    AnimalSellEvent = nil; g_modManager = nil
    g_currentMission.hud = nil; g_currentMission.animalSystem = nil; g_currentMission.missionInfo = nil
    g_i18n.formatMoney = nil; g_i18n.formatPeriod = nil; g_i18n.modEnvironments = nil
    """)
    m.run(r"""
    local l = T_listener()
    T_money(-120, 1, MoneyType.OTHER); T_money(-80, 1, nil); T_money(300, 1, MoneyType.SOLD_ANIMALS)
    eq(T_type(1, 1308, "other", "finance_other", false).amount, -120, "MOD-020 money of the game itself keeps its title")
    eq(MonthlyExpenseSheet.findAnimalType("5 goat"), nil, "MOD-020 findAnimalType without an animal system")
    eq(MonthlyExpenseSheet.getSavegameFilename(), nil, "MOD-020 savegame file without mission info")
    MonthlyExpenseSheet.saveToXMLFile(nil)
    l:update(1000); l:update(1000)
    MonthlyExpenseSheetDisplay.toggle(); l:update(16)
    assert(T_draw() > 20, "MOD-020 the sheet draws nothing")
    assert(T_has("- 120 $"), "SHEET-060 amount with the fallback money format")
    eq(T_heading(), "OCTOBER  -  Year 13", "SHEET-024 heading with the fallback month names")
    l:mouseEvent(0.5, 0.5, true, false, Input.MOUSE_BUTTON_LEFT)
    assert(T_count(MonthlyExpenseSheet.balances) > 0, "balances before deleteMap")
    l:deleteMap()
    eq(T.context, "PLAYER", "REC-060 deleteMap closes the open sheet")
    eq(T_count(MonthlyExpenseSheet.farms), 0, "REC-060 records after deleteMap")
    eq(T_count(MonthlyExpenseSheet.balances), 0, "REC-060 balances after deleteMap")
    """)
    # the other mod's event is hooked at loadMap, when it exists by then
    m2 = Mod(load_map=False)
    m2.run(r"""
    local ran = false
    ExcessAnimalsSoldEvent = {run = function(event)
        ran = MonthlyExpenseSheet.sellingAnimalType
        g_currentMission:addMoney(event.price, 1, MoneyType.SOLD_ANIMALS, true)
        return 1, 2
    end}
    local before = ExcessAnimalsSoldEvent.run
    T_listener():loadMap("map.i3d")
    assert(ExcessAnimalsSoldEvent.run ~= before, "MOD-021 ExcessAnimalsSoldEvent.run is not hooked at loadMap")
    local a, b = ExcessAnimalsSoldEvent.run({message = "Excess animals sold - 5 goat", price = 640})
    eq(a + b, 3, "CAT-050 results of the wrapped run"); eq(ran.name, "GOAT", "CAT-022 animal type found from the message")
    eq(T_type(1, 1308, "mesSold", "Goats", true).amount, 640, "CAT-021 FS25_ExcessAnimalsSold's sale is listed as Sold Goats")
    eq(MonthlyExpenseSheet.sellingAnimalType, nil, "CAT-051 marker after the run")
    """)


@test
def leaving_savegame_forgets_the_last_money_and_caches():
    """deleteMap also forgets the last recorded money, the sale markers, the mod cache and the balance timer"""
    m = Mod()
    m.run(r"""
    local l, hud = T_listener(), g_currentMission.hud
    l:update(16); l:update(300)                    -- balance check ran, timer is running
    local pay = assert(loadstring("g_currentMission:addMoney(-75, 1, MoneyType.OTHER, true) return 1", "@C:/mods/FS25_Delivery/scripts/Delivery.lua"))
    pay()
    assert(MonthlyExpenseSheet.lastRecord ~= nil, "money recorded before leaving")
    eq(MonthlyExpenseSheet.sourceMods["@C:/mods/FS25_Delivery/scripts/Delivery.lua"], "Delivery Mod", "mod cache before leaving")
    MonthlyExpenseSheet.sellingStation, MonthlyExpenseSheet.sellingFillType = {}, 2
    MonthlyExpenseSheet.sellingAnimalType, MonthlyExpenseSheet.productionPoint, MonthlyExpenseSheet.incomePlaceable = {}, {}, {}
    l:deleteMap()
    eq(MonthlyExpenseSheet.lastRecord, nil, "REC-061 the money last recorded after leaving")
    eq(T_count(MonthlyExpenseSheet.sourceMods), 0, "REC-061 the mod cache after leaving")
    eq(MonthlyExpenseSheet.balanceTimer, 0, "REC-061 the balance check starts over")
    for _, name in ipairs({"sellingStation", "sellingFillType", "sellingAnimalType", "productionPoint", "incomePlaceable"}) do
        eq(MonthlyExpenseSheet[name], nil, "REC-061 marker " .. name .. " after leaving")
    end

    -- the next savegame: a popup before any new money moves nothing, and the mod list is read again
    g_currentMission.missionInfo.savegameDirectory = "C:/savegame2"
    l:loadMap("map.i3d")
    hud:showMoneyChange(MoneyType.OTHER, "Delivery Costs")
    eq(T_count(MonthlyExpenseSheet.farms), 0, "REC-061 a popup in the next savegame records nothing")
    g_modManager.mods = {g_modManager.mods[1]}     -- FS25_Delivery is not active in this savegame
    pay()
    eq(T_type(1, 1308, "other", "finance_other@@Delivery Mod", false), nil, "REC-061 a mod of the last savegame is not named")
    eq(T_type(1, 1308, "other", "finance_other", false).amount, -75, "REC-061 the money keeps the game's type")
    l:update(16)
    eq(T_type(1, 1308, "mesUntracked", "", true), nil, "REC-061 the first update only remembers the balances")
    eq(T_type(1, 1308, "mesUntracked", "", false), nil, "REC-061 the first update only remembers the balances")
    assert(MonthlyExpenseSheet.balances[1] ~= nil, "REC-061 the balance check ran at the first update")
    """)


@test
def excess_animals_event_hooked_once():
    """loading a map again doesn't wrap FS25_ExcessAnimalsSold's event once more"""
    m = Mod(load_map=False)
    m.run(r"""
    local runs = 0
    ExcessAnimalsSoldEvent = {run = function(event)
        runs = runs + 1
        g_currentMission:addMoney(event.price, 1, MoneyType.SOLD_ANIMALS, true)
    end}
    local l = T_listener()
    l:loadMap("map.i3d")
    local hooked = ExcessAnimalsSoldEvent.run
    l:deleteMap(); l:loadMap("map.i3d"); l:deleteMap(); l:loadMap("map.i3d")
    eq(ExcessAnimalsSoldEvent.run, hooked, "MOD-022 run after loading the map again")
    local wrappers = 0
    local onAnimalSellRun = MonthlyExpenseSheet.onAnimalSellRun
    MonthlyExpenseSheet.onAnimalSellRun = function(...) wrappers = wrappers + 1; return onAnimalSellRun(...) end
    ExcessAnimalsSoldEvent.run({message = "Excess animals sold - 5 goat", price = 640})
    MonthlyExpenseSheet.onAnimalSellRun = onAnimalSellRun
    eq(wrappers, 1, "MOD-022 the sale passes the mod's wrapper once")
    eq(runs, 1, "MOD-022 the other mod's code runs once")
    eq(T_type(1, 1308, "mesSold", "Goats", true).amount, 640, "MOD-022 CAT-021 the sale is still listed as Sold Goats")
    -- a new class of that mod (loaded again) is hooked again
    local newRun = function(event) runs = runs + 10 end
    ExcessAnimalsSoldEvent = {run = newRun}
    l:loadMap("map.i3d")
    assert(ExcessAnimalsSoldEvent.run ~= newRun, "MOD-021 a new event class is hooked at loadMap")
    """)


@test
def texts_and_actions_exist_in_moddesc():
    """every mes_* text and MES_* action the Lua uses is declared in modDesc.xml"""
    src = "".join(read_script(s) for s in SCRIPTS)
    used = set(re.findall(r'"(mes_\w+)"', src))
    assert len(used) >= 20, used
    missing = sorted(k for k in used if k not in TEXTS)
    assert not missing, "MOD-013 texts missing in modDesc.xml: %s" % missing
    actions = set(re.findall(r"InputAction\.(MES_\w+)", src))
    assert actions and actions <= set(ACTIONS), "MOD-013 actions %s, declared %s" % (actions, ACTIONS)
    for action in ACTIONS:
        assert "input_" + action in TEXTS, "MOD-013 no input_%s text" % action
        assert MOD_DESC.find("inputBinding/actionBinding[@action='%s']" % action) is not None, "MOD-013 no binding for %s" % action


# ================================================================ 2. records
@test
def record_merges_same_hour():
    """charges of one type in one in-game hour become one entry; another hour or type starts a new one"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    R(1, -100, "wagePayment", "finance_wagePayment", 13, 8, 2, 9, 5)
    R(1, -50, "wagePayment", "finance_wagePayment", 13, 8, 2, 9, 40)
    R(1, -30, "purchaseFuel", "finance_purchaseFuel", 13, 8, 2, 9, 41)
    R(1, -25, "wagePayment", "finance_wagePayment", 13, 8, 2, 9, 50)     -- merges past the fuel entry
    R(1, -10, "wagePayment", "finance_wagePayment", 13, 8, 2, 10, 0)     -- next hour
    R(1, 75, "wagePayment", "finance_wagePayment", 13, 8, 2, 10, 1)      -- a refund is income: its own type
    R(2, -1, "wagePayment", "finance_wagePayment", 13, 8, 2, 10, 1)      -- another farm

    local month = MonthlyExpenseSheet.farms[1][1308]
    eq(month.year, 13, "year"); eq(month.period, 8, "period")
    eq(T_count(month.types), 3, "REC-030 types")
    local wages = month.types["wagePayment|finance_wagePayment-"]
    eq(wages.amount, -185, "REC-030 wages amount"); eq(wages.count, 4, "REC-030 wages charges"); eq(wages.isIncome, false, "REC-011 wages side")
    eq(wages.key, "wagePayment|finance_wagePayment-", "type key")
    local refund = month.types["wagePayment|finance_wagePayment+"]
    eq(refund.amount, 75, "REC-030 refund amount"); eq(refund.isIncome, true, "REC-011 refund side")
    eq(#month.entries, 4, "REC-031 REC-033 entries")
    local first = month.entries[1]
    eq(first.amount, -175, "REC-032 merged amount"); eq(first.count, 3, "REC-032 merged count"); eq(first.minute, 50, "REC-032 minute of the last charge")
    eq(first.day, 2, "REC-031 day"); eq(first.hour, 9, "REC-031 hour")
    eq(month.entries[3].amount, -10, "REC-033 next hour entry"); eq(month.entries[3].count, 1, "REC-033 next hour count")
    eq(#MonthlyExpenseSheet.farms[2][1308].entries, 1, "REC-014 entries of farm 2")
    """)


@test
def add_money_filter_and_time():
    """the addMoney hook: what is ignored, the default type, and the in-game date and time of the entry"""
    m = Mod()
    m.run(r"""
    T_at(13, 8, 3, 14, 37)
    T_money(0.004, 1, MoneyType.FUEL)                       -- too small
    T_money(-500, FarmManager.SPECTATOR_FARM_ID, MoneyType.FUEL)
    g_currentMission:addMoney(nil, 1, MoneyType.FUEL)
    g_currentMission:addMoney(-5, nil, MoneyType.FUEL)
    eq(T_count(MonthlyExpenseSheet.farms), 0, "REC-012 farms with records after ignored money")
    eq(#T.addMoneyCalls, 4, "REC-012 the game's addMoney ran every time")

    T_money(-42.5, 2, nil)                                   -- no money type: other, no title
    local other = T_type(2, 1308, "other", "", false)
    assert(other ~= nil, "CAT-010 money without a type is not recorded as other")
    eq(other.amount, -42.5, "amount")
    local entry = MonthlyExpenseSheet.farms[2][1308].entries[1]
    eq(entry.day, 3, "REC-021 day"); eq(entry.hour, 14, "REC-021 hour"); eq(entry.minute, 37, "REC-021 minute")

    g_currentMission.environment.dayTime = 23 * 3600000 + 59 * 60000 + 59999
    local year, period, day, hour, minute = MonthlyExpenseSheet.getNow()
    eq(hour, 23, "REC-021 last hour of the day"); eq(minute, 59, "REC-021 last minute of the day")
    g_currentMission.environment = {}
    year, period, day, hour, minute = MonthlyExpenseSheet.getNow()
    eq(year * 100 + period, 101, "REC-022 defaults without a date"); eq(day + hour + minute, 1, "REC-022 default day and time")
    """)
    # on a multiplayer client nothing is recorded: the server keeps the records
    c = Mod(server=False)
    c.run(r"""
    T_money(-500, 1, MoneyType.FUEL)
    g_currentMission.hud:showMoneyChange(MoneyType.FUEL, "Some text")
    T_listener():update(1000); T_listener():update(1000)
    eq(T_count(MonthlyExpenseSheet.farms), 0, "REC-013 records on a client")
    eq(T_count(MonthlyExpenseSheet.balances), 0, "REC-052 balance checks on a client")
    """)


@test
def month_and_year_rollover():
    """each in-game month gets its own records; period 12 is followed by period 1 of the next year"""
    m = Mod()
    m.run(r"""
    eq(MonthlyExpenseSheet.getMonthKey(13, 8), 1308, "month key")
    T_at(13, 11, 4, 23, 59); T_money(-10, 1, MoneyType.FUEL)
    T_at(13, 12, 1, 0, 0);   T_money(-20, 1, MoneyType.FUEL)
    T_at(14, 1, 1, 0, 0);    T_money(-40, 1, MoneyType.FUEL)
    local months = MonthlyExpenseSheet.farms[1]
    eq(T_count(months), 3, "REC-020 months")
    eq(months[1311].types["purchaseFuel|finance_purchaseFuel-"].amount, -10, "REC-020 period 11")
    eq(months[1312].types["purchaseFuel|finance_purchaseFuel-"].amount, -20, "REC-020 period 12")
    eq(months[1401].types["purchaseFuel|finance_purchaseFuel-"].amount, -40, "REC-020 period 1 of the next year")
    eq(months[1401].year, 14, "year"); eq(months[1401].period, 1, "period")
    eq(#months[1312].entries, 1, "entries of period 12")

    local D = MonthlyExpenseSheetDisplay
    eq(D.getPreviousMonthKey(1401), 1312, "month before period 1")
    eq(D.getPreviousMonthKey(1312), 1311, "month before period 12")
    T_at(14, 1, 1, 8, 0)
    local keys = D.getSortedMonthKeys()
    eq(table.concat(keys, ","), "1311,1312,1401", "sorted months")
    """)


@test
def limits_months_and_entries():
    """only the newest 24 months and the newest 400 entries of a month are kept"""
    m = Mod()
    m.run(r"""
    eq(MonthlyExpenseSheet.MAX_MONTHS, 24, "MAX_MONTHS"); eq(MonthlyExpenseSheet.MAX_ENTRIES_PER_MONTH, 400, "MAX_ENTRIES")
    for year = 1, 3 do
        for period = 1, 12 do MonthlyExpenseSheet.record(1, -year, "other", "", year, period, 1, 0, 0) end
    end
    local months = MonthlyExpenseSheet.farms[1]
    eq(T_count(months), 24, "REC-040 months kept")
    eq(months[112], nil, "REC-040 the oldest year is gone"); assert(months[201] ~= nil and months[312] ~= nil, "REC-040 newest months missing")

    -- 410 entries in one month (one per hour): the first 10 drop out, the type's total keeps everything
    for i = 0, 409 do
        MonthlyExpenseSheet.record(2, -1, "other", "", 5, 1, 1 + math.floor(i / 24), i % 24, 0)
    end
    local month = MonthlyExpenseSheet.farms[2][501]
    eq(#month.entries, 400, "REC-041 entries kept")
    eq(month.entries[1].hour, 10, "REC-041 oldest kept entry"); eq(month.entries[400].day, 18, "REC-041 newest entry")
    eq(month.types["other|-"].amount, -410, "REC-041 type total"); eq(month.types["other|-"].count, 410, "REC-041 type charges")
    """)


@test
def category_selling_and_production():
    """sales at a selling station and a production point's direct sales are listed as "sold <product>" """
    m = Mod()
    m.run(r"""
    local station = {}
    local a, b = SellingStation.sellFillType(station, 1, 100, 2, "extra")
    eq(a, "sold", "CAT-050 first result"); eq(b, 200, "CAT-050 second result"); eq(station.extra, "extra", "CAT-050 further arguments")
    eq(MonthlyExpenseSheet.sellingFillType, nil, "CAT-051 fill type marker after the sale")
    eq(MonthlyExpenseSheet.sellingStation, nil, "CAT-051 station marker after the sale")
    local wheat = T_type(1, 1308, "mesSold", "Wheat", true)
    assert(wheat ~= nil, "CAT-020 the sale is not listed under the fill type"); eq(wheat.amount, 200, "CAT-020 amount")
    eq(T_type(1, 1308, "soldProducts", "finance_soldProducts", true), nil, "CAT-020 the sale under the game's own type")
    SellingStation.sellFillType(station, 1, 5, 99)           -- unknown fill type: the game's own type
    eq(T_type(1, 1308, "soldProducts", "finance_soldProducts", true).amount, 10, "CAT-020 sale of an unknown fill type")

    local mill = {farmId = 1, outputFillTypeIdsDirectSell = {[3] = true},
        activeProductions = {{outputs = {{type = 3}, {type = 4, sellDirectly = true}, {type = 5}, {type = 3}}}, {outputs = {{type = 9, sellDirectly = true}}}}}
    local bakery = {farmId = 1, activeProductions = {{outputs = {{type = 5, sellDirectly = true}}}}}
    eq(MonthlyExpenseSheet.getProductionSaleText(mill), "Flour, Bread, 9", "CAT-023 products sold directly")
    eq(MonthlyExpenseSheet.getProductionSaleText({}), "?", "CAT-023 production point without productions")
    local r1, r2 = ProductionPoint.directSell(mill, 700)
    eq(r1, "done", "CAT-050 first result"); eq(r2, 700, "CAT-050 second result")
    eq(T_type(1, 1308, "mesSold", "Flour, Bread, 9", true).amount, 700, "CAT-023 direct sale")
    eq(MonthlyExpenseSheet.productionPoint, nil, "CAT-051 marker after the call")
    ProductionPoint.outer(mill, bakery, 40)                  -- nested: the outer point is back after the inner call
    eq(T_type(1, 1308, "mesSold", "Cake", true).amount, 40, "CAT-025 inner point")
    eq(T_type(1, 1308, "mesSold", "Flour, Bread, 9", true).amount, 740, "CAT-025 outer point")
    eq(MonthlyExpenseSheet.productionPoint, nil, "CAT-025 CAT-051 marker after the nested call")
    ProductionPoint.directSell(mill, -15)                    -- a cost inside a production point is not a sale
    eq(T_type(1, 1308, "soldProducts", "finance_soldProducts", false).amount, -15, "CAT-024 cost of a production point")
    -- costs while a selling station or an animal sale runs keep their own type too
    MonthlyExpenseSheet.sellingFillType = 2; T_money(-8, 1, MoneyType.FUEL); MonthlyExpenseSheet.clearContext()
    eq(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false).amount, -8, "CAT-024 cost during a selling station sale")
    MonthlyExpenseSheet.sellingAnimalType = g_currentMission.animalSystem.types[1]; T_money(-9, 1, MoneyType.FUEL)
    MonthlyExpenseSheet.clearContext()
    eq(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false).amount, -17, "CAT-024 cost during an animal sale")
    eq(T_type(1, 1308, "mesSold", "Wheat", true).amount, 200, "CAT-024 the sale's own row got no costs")
    eq(T_type(1, 1308, "mesSold", "Goats", false), nil, "CAT-024 no sale row for a cost")
    """)


@test
def category_generator_and_stale_marker():
    """hourly income of placeables is listed per placeable (numbered when the farm has several);
    a marker left behind by a game function that failed is cleared in update"""
    m = Mod()
    m.run(r"""
    local function placeable(config, name, farmId, income)
        return {configFileName = config, income = income, spec_incomePerHour = {}, getName = function() return name end,
                getOwnerFarmId = function() return farmId end}
    end
    local solar = placeable("solar.xml", "Solar Panel", 1, 30)
    local wind1, wind2 = placeable("wind.xml", "Wind Turbine", 1, 100), placeable("wind.xml", "Wind Turbine", 1, 110)
    local otherFarm = placeable("wind.xml", "Wind Turbine", 2, 90)
    local shed = placeable("wind.xml", "Wind Turbine", 1, 0); shed.spec_incomePerHour = nil
    g_currentMission.placeableSystem.placeables = {solar, wind1, otherFarm, shed, wind2}

    eq(PlaceableIncomePerHour.onHourChanged(solar), "hour done", "CAT-050 result of the game function")
    PlaceableIncomePerHour.onHourChanged(wind1); PlaceableIncomePerHour.onHourChanged(wind2)
    PlaceableIncomePerHour.onHourChanged(otherFarm)
    eq(MonthlyExpenseSheet.incomePlaceable, nil, "CAT-051 marker after the call")
    eq(T_type(1, 1308, "mesGenerator", "Solar Panel", true).amount, 30, "CAT-030 single placeable")
    eq(T_type(1, 1308, "mesGenerator", "Wind Turbine 1", true).amount, 100, "CAT-031 first of two")
    eq(T_type(1, 1308, "mesGenerator", "Wind Turbine 2", true).amount, 110, "CAT-031 second of two")
    eq(T_type(2, 1308, "mesGenerator", "Wind Turbine", true).amount, 90, "CAT-031 the other farm's only turbine")

    -- other money while a placeable is being paid keeps its own type
    MonthlyExpenseSheet.incomePlaceable = solar
    T_money(-5, 1, MoneyType.FUEL)
    eq(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false).amount, -5, "CAT-032 other money type")

    -- the game function fails: the marker stays until the next frame, then it is gone
    solar.broken = true
    local ok = pcall(PlaceableIncomePerHour.onHourChanged, solar)
    eq(ok, false, "the failing game function"); eq(MonthlyExpenseSheet.incomePlaceable, solar, "CAT-051 marker after the failure")
    MonthlyExpenseSheet.sellingFillType = 2; MonthlyExpenseSheet.sellingAnimalType = {}; MonthlyExpenseSheet.productionPoint = {}
    T_listener():update(16)
    eq(MonthlyExpenseSheet.incomePlaceable, nil, "CAT-051 placeable marker after update")
    eq(MonthlyExpenseSheet.sellingFillType, nil, "CAT-051 fill type marker after update")
    eq(MonthlyExpenseSheet.sellingAnimalType, nil, "CAT-051 animal marker after update")
    eq(MonthlyExpenseSheet.productionPoint, nil, "CAT-051 production point marker after update")
    """)


@test
def category_animals_and_popup_text():
    """animal sales are listed per animal type; money a mod announces with its own popup text moves under that text"""
    m = Mod()
    m.run(r"""
    local goat, cow = g_currentMission.animalSystem.types[1], g_currentMission.animalSystem.types[2]
    eq(AnimalSellEvent.run({husbandry = {spec_husbandryAnimals = {animalType = goat}}, price = 900, farmId = 1}), "animals sold", "CAT-050 result")
    AnimalSellEvent.run({object = {spec_husbandryAnimals = {animalType = cow}}, price = 400, farmId = 1})
    eq(MonthlyExpenseSheet.sellingAnimalType, nil, "CAT-051 marker after the sale")
    eq(T_type(1, 1308, "mesSold", "Goats", true).amount, 900, "CAT-021 type with a group title")
    eq(T_type(1, 1308, "mesSold", "Cow", true).amount, 400, "CAT-021 type without a group title")
    eq(MonthlyExpenseSheet.getAnimalTitle({name = "WATER_BUFFALO"}), "Water buffalo", "CAT-021 title from the name")
    eq(MonthlyExpenseSheet.getAnimalTitle({name = "COW", groupTitle = ""}), "Cow", "CAT-021 title with an empty group title")
    eq(MonthlyExpenseSheet.getAnimalTitle({}), "?", "CAT-021 title without a name")
    eq(MonthlyExpenseSheet.findAnimalType("Excess animals sold - 5 Goat"), goat, "CAT-022 animal named in a text")
    eq(MonthlyExpenseSheet.findAnimalType("nothing here"), nil, "CAT-022 text without an animal")

    -- popup of a mod: "Delivery Costs 12 - 3" -> listed as "Delivery Costs", numbers left out
    local hud = g_currentMission.hud
    T_at(13, 8, 2, 7, 15)
    T_money(-60, 1, MoneyType.OTHER); hud:showMoneyChange(MoneyType.OTHER, "Delivery Costs 12 - 3")
    T_money(-40, 1, MoneyType.OTHER); hud:showMoneyChange(MoneyType.OTHER, " - Delivery Costs 7")
    eq(#hud.shown, 2, "CAT-050 the game's showMoneyChange still runs")
    local popup = T_type(1, 1308, "mesPopup", "Delivery Costs", false)
    assert(popup ~= nil, "CAT-041 no row for the popup text"); eq(popup.amount, -100, "CAT-041 popup amount"); eq(popup.count, 2, "CAT-041 popup charges")
    eq(T_type(1, 1308, "other", "finance_other", false), nil, "CAT-041 the money is still listed under the old type")
    local entries, n = MonthlyExpenseSheet.farms[1][1308].entries, 0
    for _, e in ipairs(entries) do
        assert(e.typeKey ~= "other|finance_other-", "CAT-041 an entry of the old type is left")
        if e.typeKey == "mesPopup|Delivery Costs-" then n = n + 1; eq(e.amount, -100, "CAT-041 entry amount"); eq(e.count, 2, "CAT-041 entry count"); eq(e.minute, 15, "CAT-041 entry minute") end
    end
    eq(n, 1, "CAT-041 popup entries")

    -- animals sold by a mod's popup: one row per animal type
    T_money(250, 1, MoneyType.SOLD_ANIMALS); hud:showMoneyChange(MoneyType.SOLD_ANIMALS, "Excess animals - 5 goat")
    eq(T_type(1, 1308, "mesSold", "Goats", true).amount, 1150, "CAT-042 animals sold by popup")

    -- not moved: the popup is for another money type, has no text, or nothing was recorded just before
    T_money(-7, 1, MoneyType.FUEL); hud:showMoneyChange(MoneyType.WAGES, "Wrong type")
    T_money(-7, 1, MoneyType.FUEL); hud:showMoneyChange(MoneyType.FUEL, nil)
    T_money(-7, 1, MoneyType.FUEL); hud:showMoneyChange(MoneyType.FUEL, " 12 - ")
    hud:showMoneyChange(MoneyType.FUEL, "Second popup without new money")
    eq(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false).amount, -21, "CAT-043 money that keeps its type")
    eq(T_type(1, 1308, "mesPopup", "Wrong type", false), nil, "CAT-043 popup of another money type")
    eq(T_type(1, 1308, "mesPopup", "Second popup without new money", false), nil, "CAT-043 popup without money")
    """)


@test
def popup_counts_only_for_money_just_recorded():
    """a popup names money recorded within the last second; older money keeps its category"""
    m = Mod()
    m.run(r"""
    local l, hud = T_listener(), g_currentMission.hud
    T_at(13, 8, 2, 7, 15)
    T_money(-30, 1, MoneyType.OTHER)
    l:update(400); l:update(500)                            -- 900 ms later: still the popup's money
    hud:showMoneyChange(MoneyType.OTHER, "Delivery Costs")
    eq(T_type(1, 1308, "mesPopup", "Delivery Costs", false).amount, -30, "CAT-044 a popup within the second moves the money")
    T_money(-20, 1, MoneyType.OTHER)
    l:update(600); l:update(401)                            -- 1001 ms later, no new money
    hud:showMoneyChange(MoneyType.OTHER, "Late popup")
    eq(T_type(1, 1308, "mesPopup", "Late popup", false), nil, "CAT-044 a later popup with no new money moves nothing")
    eq(T_type(1, 1308, "other", "finance_other", false).amount, -20, "CAT-044 the old change keeps its category")
    eq(MonthlyExpenseSheet.lastRecord, nil, "CAT-044 the record is no longer the popup's after a second")
    T_money(-5, 1, MoneyType.OTHER); l:update(1000)         -- exactly a second: still counts
    hud:showMoneyChange(MoneyType.OTHER, "Delivery Costs")
    eq(T_type(1, 1308, "mesPopup", "Delivery Costs", false).amount, -35, "CAT-044 a popup a second later still counts")
    """)


@test
def category_other_money_gets_mod_name():
    """the game's "other" money paid from another mod's script is listed under that mod's title"""
    m = Mod()
    m.run(r"""
    local pay = assert(loadstring("g_currentMission:addMoney(-75, 1, MoneyType.OTHER, true) return 1", "@C:/mods/FS25_Delivery/scripts/Delivery.lua"))
    pay(); pay()
    local t = T_type(1, 1308, "other", "finance_other@@Delivery Mod", false)
    assert(t ~= nil, "CAT-040 no row with the mod's title"); eq(t.amount, -150, "CAT-040 amount")
    eq(MonthlyExpenseSheet.getTypeName(t), "Delivery Mod", "CAT-040 name of the row")
    -- the mod's own type and title are kept
    local own = assert(loadstring("g_currentMission:addMoney(-9, 1, MoneyType.FUEL, true) return 1", "@C:/mods/FS25_Delivery/scripts/Fuel.lua"))
    own()
    eq(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false).amount, -9, "CAT-040 money with a real type")
    -- money from this mod's own directory or the game is not credited to a mod
    local game = assert(loadstring("g_currentMission:addMoney(-3, 1, MoneyType.OTHER, true) return 1", "@C:/mods/FS25_MonthlyExpenseSheet/x.lua"))
    game()
    eq(T_type(1, 1308, "other", "finance_other", false).amount, -3, "CAT-040 money of the game itself")
    """)


@test
def balance_check_untracked_changes():
    """a farm balance that changes without addMoney shows up as untracked; recorded money is not counted twice"""
    m = Mod()
    m.run(r"""
    local l, farm = T_listener(), g_farmManager.farms[1]
    l:update(16)                                   -- first check: only remembers the balances
    eq(T_count(MonthlyExpenseSheet.farms), 0, "REC-052 records after the first check")
    T_money(-200, 1, MoneyType.FUEL)              -- goes through addMoney
    farm.money = farm.money + 5000                 -- a mod changes the balance directly
    g_farmManager.farms[0].money = 123             -- spectators are ignored
    l:update(500)
    eq(T_type(1, 1308, "mesUntracked", "", true), nil, "REC-050 checked before the interval was over")
    l:update(500)
    local untracked = T_type(1, 1308, "mesUntracked", "", true)
    assert(untracked ~= nil, "REC-050 REC-051 the direct change was not recorded"); eq(untracked.amount, 5000, "REC-051 untracked amount")
    eq(T_type(1, 1308, "purchaseFuel", "finance_purchaseFuel", false).amount, -200, "REC-052 recorded money")
    eq(MonthlyExpenseSheet.farms[0], nil, "REC-052 spectator farm"); eq(MonthlyExpenseSheet.farms[2], nil, "REC-051 farm without changes")
    l:update(1000); l:update(1000)
    eq(untracked.count, 1, "REC-052 the change is recorded once")
    farm.money = farm.money - 0.5; l:update(1000)  -- under 1: ignored
    eq(T_type(1, 1308, "mesUntracked", "", false), nil, "REC-051 tiny change")
    farm.money = farm.money - 300; l:update(1000)
    eq(T_type(1, 1308, "mesUntracked", "", false).amount, -300, "REC-051 untracked expense")
    """)


@test
def type_names():
    """the text shown for a category"""
    m = Mod()
    m.run(r"""
    local function name(statistic, title, isIncome)
        return MonthlyExpenseSheet.getTypeName({statistic = statistic, title = title, isIncome = isIncome == true})
    end
    eq(name("mesUntracked", ""), "Untracked balance changes", "CAT-015 untracked")
    eq(name("mesPopup", "Delivery Costs"), "Delivery Costs", "CAT-015 popup text")
    eq(name("mesSold", "Wheat"), "Sold Wheat", "CAT-015 sold")
    eq(name("mesGenerator", "Wind Turbine 2"), "Generator: Wind Turbine 2", "CAT-015 generator")
    eq(name("other", "finance_other@@Delivery Mod"), "Delivery Mod", "CAT-040 mod that paid")
    eq(name("wagePayment", "finance_wagePayment"), "Wages", "CAT-011 the game's text of the title")
    eq(name("other", "uwm_finance_expense"), "Trading expense", "CAT-011 text of another mod")
    eq(name("other", "uwm_finance_depotExpense"), "Uwm depot expense", "CAT-012 unknown text key as words")
    eq(name("other", "Delivery Costs (2.5%)"), "Delivery Costs (2.5%)", "CAT-012 plain text")
    eq(name("purchaseFuel", ""), "Fuel", "CAT-011 the game's text of the statistic")
    eq(name("other", "", true), "Other", "CAT-013 other, with the game's finance_other text")
    eq(name("", nil, false), "Other expenses", "CAT-013 no statistic and no title")
    T_TEXTS.finance_other = nil                                -- without that text: the mod's own
    eq(name("other", "", true), "Other income", "CAT-013 other income")
    eq(name("other", "", false), "Other expenses", "CAT-013 other expenses")
    eq(name("other", "finance_other", false), "Other expenses", "CAT-013 other with the game's title")
    eq(name("harvestIncome", "finance_unknownKey"), "Harvest Income", "CAT-014 statistic as words")
    eq(MonthlyExpenseSheet.keyToWords("finance"), "finance", "CAT-012 key with nothing left")
    eq(MonthlyExpenseSheet.findModText("nope"), nil, "CAT-011 text no mod has")
    """)


@test
def savegame_round_trip():
    """saving with the savegame and loading again gives the same records"""
    m = Mod()
    m.run(r"""
    T_at(13, 7, 4, 22, 10); T_money(-1234.5, 1, MoneyType.WAGES); T_money(-10.25, 1, MoneyType.WAGES)
    T_at(13, 8, 1, 6, 0);   T_money(-99, 1, nil); T_money(4100, 1, MoneyType.SOLD_ANIMALS)
    MonthlyExpenseSheet.record(1, -115, "other", 'Delivery Costs (2.5%) <"&">', 13, 8, 1, 6, 30)
    T_at(14, 1, 2, 0, 5);   T_money(-7, 2, MoneyType.FUEL)
    SAVED = T_dump(MonthlyExpenseSheet.farms[1]); SAVED2 = T_dump(MonthlyExpenseSheet.farms[2])
    g_currentMission.missionInfo:saveToXMLFile()
    eq(T.saveCalls, 1, "SAVE-010 the game's own save still runs")
    eq(MonthlyExpenseSheet.getSavegameFilename(), "C:/savegame1/monthlyExpenseSheet.xml", "SAVE-010 file name")
    """)
    assert list(m.disk) == ["C:/savegame1/monthlyExpenseSheet.xml"], "SAVE-010 files written: %s" % list(m.disk)
    assert not m.xml, "XML handle left open after saving"
    root = m.disk["C:/savegame1/monthlyExpenseSheet.xml"]
    assert root.tag == "monthlyExpenseSheet" and len(root.findall("farm")) == 2, "SAVE-011 %s" % ET.tostring(root)
    # SAVE-011 the attributes of a farm, a month, a category and a charge
    farm1 = [f for f in root.findall("farm") if f.get("id") == "1"]
    assert len(farm1) == 1, "SAVE-011 farm 1 by its id: %s" % ET.tostring(root)
    months = {(mo.get("year"), mo.get("period")): mo for mo in farm1[0].findall("month")}
    assert sorted(months) == [("13", "7"), ("13", "8")], "SAVE-011 months of farm 1: %s" % sorted(months)
    (wages,) = months[("13", "7")].findall("type")
    assert (wages.get("statistic"), wages.get("title"), wages.get("isIncome"), float(wages.get("amount")), wages.get("count")) \
        == ("wagePayment", "finance_wagePayment", "false", -1244.75, "2"), "SAVE-011 category %s" % wages.attrib
    (charge,) = months[("13", "7")].findall("entry")
    assert (charge.get("type"), charge.get("day"), charge.get("hour"), charge.get("minute"), float(charge.get("amount")),
            charge.get("count")) == ("wagePayment|finance_wagePayment-", "4", "22", "10", -1244.75, "2"), \
        "SAVE-011 charge %s" % charge.attrib
    sold = [t for t in months[("13", "8")].findall("type") if t.get("statistic") == "soldAnimals"]
    assert len(sold) == 1 and sold[0].get("isIncome") == "true", "SAVE-011 income category %s" % [t.attrib for t in sold]
    m.run(r"""
    MonthlyExpenseSheet.farms = {junk = true}
    MonthlyExpenseSheet.loadFromXMLFile()
    eq(T_count(MonthlyExpenseSheet.farms), 2, "farms loaded")
    eq(T_dump(MonthlyExpenseSheet.farms[1]), SAVED, "SAVE-020 farm 1 after loading")
    eq(T_dump(MonthlyExpenseSheet.farms[2]), SAVED2, "SAVE-020 farm 2 after loading")
    assert(T.log[#T.log]:find("Loaded records from C:/savegame1/monthlyExpenseSheet.xml", 1, true), "SAVE-020 no log line for loading")
    -- loaded records go on like before: same hour merges into the loaded entry
    T_at(14, 1, 2, 0, 50); T_money(-3, 2, MoneyType.FUEL)
    eq(#MonthlyExpenseSheet.farms[2][1401].entries, 1, "SAVE-023 entries after another charge")
    eq(MonthlyExpenseSheet.farms[2][1401].entries[1].amount, -10, "SAVE-023 merged amount")
    """)
    assert not m.xml, "XML handle left open after loading"
    # loadMap on the server reads the file; a new savegame (no file, no directory) starts empty
    m.run(r"""
    MonthlyExpenseSheet.farms = {}
    T_listener():loadMap("map.i3d")
    eq(T_count(MonthlyExpenseSheet.farms), 2, "SAVE-020 farms after loadMap")
    g_currentMission.missionInfo.savegameDirectory = "C:/savegame2"; T_listener():loadMap("map.i3d")
    eq(T_count(MonthlyExpenseSheet.farms), 0, "SAVE-021 farms of a savegame without a file")
    g_currentMission.missionInfo.savegameDirectory = nil
    MonthlyExpenseSheet.loadFromXMLFile(); g_currentMission.missionInfo:saveToXMLFile()
    """)
    assert len(m.disk) == 1, "SAVE-012 written without a savegame folder: %s" % list(m.disk)
    m.run(r"""
    g_currentMission.missionInfo.savegameDirectory = ""
    eq(MonthlyExpenseSheet.getSavegameFilename(), nil, "SAVE-013 no file name for an empty savegame folder")
    MonthlyExpenseSheet.farms = {}; T_listener():loadMap("map.i3d")
    eq(T_count(MonthlyExpenseSheet.farms), 0, "SAVE-013 nothing read from an empty savegame folder")
    MonthlyExpenseSheet.farms[1] = {}
    g_currentMission.missionInfo:saveToXMLFile()
    """)
    assert list(m.disk) == ["C:/savegame1/monthlyExpenseSheet.xml"],         "SAVE-013 written with an empty savegame folder name: %s" % list(m.disk)
    # a client neither loads nor saves
    c = Mod(server=False)
    c.disk["C:/savegame1/monthlyExpenseSheet.xml"] = root
    c.run(r"""
    T_listener():loadMap("map.i3d")
    eq(T_count(MonthlyExpenseSheet.farms), 0, "SAVE-021 records loaded on a client")
    MonthlyExpenseSheet.farms[1] = {}
    g_currentMission.missionInfo.savegameDirectory = "C:/client"; g_currentMission.missionInfo:saveToXMLFile()
    """)
    assert list(c.disk) == ["C:/savegame1/monthlyExpenseSheet.xml"], "SAVE-012 written on a client: %s" % list(c.disk)


@test
def savegame_entry_without_type():
    """a saved charge without its type attribute is loaded as "other" money of the right side and shows in the details"""
    m = Mod(load_map=False)
    root = ET.fromstring(
        '<monthlyExpenseSheet><farm id="1"><month year="13" period="8">'
        '<type statistic="other" title="" isIncome="false" amount="-50" count="1"/>'
        '<type statistic="other" title="" isIncome="true" amount="20" count="1"/>'
        '<entry day="2" hour="7" minute="15" amount="-50" count="1"/>'
        '<entry day="3" hour="8" minute="30" amount="20" count="1"/>'
        '<entry type="other|-" day="4" hour="9" minute="45" amount="0" count="1"/>'
        '</month></farm></monthlyExpenseSheet>')
    m.disk["C:/savegame1/monthlyExpenseSheet.xml"] = root
    m.run(r"""
    T_listener():loadMap("map.i3d")
    local month = MonthlyExpenseSheet.farms[1][1308]
    eq(#month.entries, 3, "entries loaded")
    eq(month.entries[1].typeKey, MonthlyExpenseSheet.getType(month, "other", "", false).key, "SAVE-022 key of an expense without a type")
    eq(month.entries[2].typeKey, MonthlyExpenseSheet.getType(month, "other", "", true).key, "SAVE-022 key of an income without a type")
    eq(month.entries[3].typeKey, "other|-", "key that was saved")
    eq(T_count(month.types), 2, "types after loading")
    MonthlyExpenseSheetDisplay.open(); T_draw()
    assert(T_has("Oct 2   07:15") and T_has("- $50"), "SAVE-022 the expense without a type is missing in the details")
    assert(not T_has("Oct 3   08:30"), "the income is listed with the expenses")
    T_press("LR", 1); T_draw()
    assert(T_has("Oct 3   08:30") and T_has("+ $20"), "SAVE-022 the income without a type is missing in the details")
    """)


# ================================================================ 3. multiplayer events
SAMPLE_RECORDS = r"""
T_at(13, 7, 4, 22, 10); T_money(-1234.5, 1, MoneyType.WAGES); T_money(-10.25, 1, MoneyType.WAGES)
T_at(13, 8, 1, 6, 0);   T_money(-99, 1, nil); T_money(4100, 1, MoneyType.SOLD_ANIMALS)
MonthlyExpenseSheet.record(1, -115, "other", "Delivery Costs (2.5%)", 13, 8, 1, 6, 30)
T_at(13, 8, 4, 23, 59); T_money(-0.5, 1, MoneyType.FUEL)
T_at(13, 8, 2, 9, 0);   T_money(-77, 2, MoneyType.FUEL)
"""


@test
def request_event_stream_and_server_answer():
    """MESRequestEvent: the farm survives the stream; the server answers only the player's own farm"""
    m = Mod()
    m.run(SAMPLE_RECORDS + r"""
    local sent = MESRequestEvent.new(1)
    eq(getmetatable(sent).__index, MESRequestEvent, "class of the event")
    sent:writeStream(1, T.serverConnection)
    """)
    assert m.stream == [("uintN", 4, 1)], "MP-010 the request in the stream: %s" % m.stream
    m.run(r"""
    g_farmManager.userFarms = {[7] = 1, [8] = 2}
    local client = T_connection(false, 7)
    local received = MESRequestEvent.emptyNew()
    received:readStream(1, client)
    eq(received.farmId, 1, "farm read from the stream")
    eq(#client.sent, 1, "MP-011 answers to the requesting connection")
    local answer = client.sent[1]
    eq(getmetatable(answer).__index, MESDataEvent, "class of the answer")
    eq(answer.farmId, 1, "MP-011 farm of the answer"); eq(answer.months, MonthlyExpenseSheet.farms[1], "MP-020 months of the answer")
    eq(#T.serverConnection.sent, 0, "MP-011 events sent anywhere else")

    -- another farm's records are not handed out, nor to a player without a farm
    local nosy = T_connection(false, 8); MESRequestEvent.new(1):run(nosy)
    eq(#nosy.sent, 0, "MP-011 answers for another farm")
    local stranger = T_connection(false, 99); MESRequestEvent.new(1):run(stranger)
    eq(#stranger.sent, 0, "MP-011 answers for a player without a farm")
    -- a farm without records gets an empty answer
    g_farmManager.farms[3] = {farmId = 3, money = 0}; g_farmManager.userFarms[9] = 3
    local newFarm = T_connection(false, 9); MESRequestEvent.new(3):run(newFarm)
    eq(#newFarm.sent, 1, "MP-012 answers for a farm without records"); eq(next(newFarm.sent[1].months), nil, "MP-012 its months")
    -- on a client (the event came from the server) nothing happens
    local fromServer = T_connection(true, 7); MESRequestEvent.new(1):run(fromServer)
    eq(#fromServer.sent, 0, "MP-013 answers on a client")
    """)
    assert not m.stream, "stream not read to the end: %s" % m.stream


@test
def data_event_stream_round_trip():
    """MESDataEvent: all months, types and entries survive writeStream -> readStream"""
    m = Mod()
    m.run(SAMPLE_RECORDS + r"""
    local months = MonthlyExpenseSheet.farms[1]
    -- an entry whose type is gone is left out instead of breaking the stream
    table.insert(months[1308].entries, 2, {typeKey = "ghost|-", day = 1, hour = 1, minute = 1, amount = -1, count = 1})
    MESDataEvent.new(1, months):writeStream(5, T_connection(false, 7))
    table.remove(months[1308].entries, 2)
    EXPECTED = T_dump(months)
    """)
    kinds = [k for k, _, _ in m.stream]
    assert kinds[:5] == ["uintN", "u16", "u16", "u8", "u16"], kinds[:5]
    assert kinds.count("str") == 2 * 5, "strings in the stream: %d" % kinds.count("str")   # 5 types in 2 months
    m.run(r"""
    g_server = nil                                            -- now the receiving client
    local received = MESDataEvent.emptyNew()
    received:readStream(5, T.serverConnection)
    eq(received.farmId, 1, "farm")
    eq(T_dump(received.months), EXPECTED, "MP-020 MP-021 records after the stream")
    eq(received.months[1308].types["other|Delivery Costs (2.5%)-"].isIncome, false, "MP-020 isIncome is a boolean")
    eq(T_dump(MonthlyExpenseSheetDisplay.getMonths()), EXPECTED, "MP-022 records the sheet shows")
    """)
    assert not m.stream, "stream not read to the end: %s" % m.stream
    # nothing recorded: an empty answer is fine too
    m.run(r"""
    MESDataEvent.new(1, {}):writeStream(6, T.serverConnection)
    local empty = MESDataEvent.emptyNew(); empty:readStream(6, T.serverConnection)
    eq(next(empty.months), nil, "MP-012 months of an empty answer")
    eq(next(MonthlyExpenseSheetDisplay.getMonths()), nil, "the sheet after an empty answer")
    """)
    assert not m.stream, m.stream


@test
def data_event_large_amounts_arrive_whole():
    """amounts above what a 32-bit float holds arrive to the dollar, cents included"""
    m = Mod()
    m.run(r"""
    T_at(13, 8, 1, 6, 0)
    T_money(16777217.37, 1, MoneyType.SOLD_ANIMALS)        -- 2^24 + 1: the first whole dollar a Float32 loses
    T_at(13, 8, 1, 7, 0)
    T_money(123456789.5, 1, MoneyType.SOLD_ANIMALS)
    T_money(-987654321012.25, 1, MoneyType.WAGES)          -- beyond a 32-bit integer too
    MESDataEvent.new(1, MonthlyExpenseSheet.farms[1]):writeStream(5, T_connection(false, 7))
    """)
    kinds = [k for k, _, _ in m.stream]
    # month header, 2 types: (str, str, bool, i32, i32, f32, i32 count), entries: (u16, u8, u8, u8, i32, i32, f32, i32)
    assert kinds.count("f32") == 2 + 3, "MP-025 one Float32 (the cents) per amount: %s" % kinds
    assert kinds.count("i32") == (2 + 3) * 2 + 5, "MP-025 two Int32 per amount plus the counts: %s" % kinds
    first = kinds.index("bool") + 1
    assert kinds[first:first + 4] == ["i32", "i32", "f32", "i32"], \
        "MP-025 a total goes as Int32 high, Int32 low, Float32 cents, then the count: %s" % kinds[first:first + 4]
    m.run(r"""
    g_server = nil
    local received = MESDataEvent.emptyNew()
    received:readStream(5, T.serverConnection)
    local sold = received.months[1308].types["soldAnimals|finance_soldAnimals+"]
    local wages = received.months[1308].types["wagePayment|finance_wagePayment-"]
    eq(math.floor(sold.amount), 140234006, "MP-025 a total above 16.7 million arrives to the dollar")
    assert(math.abs(sold.amount - 140234006.87) < 0.001, "MP-025 with its cents: " .. string.format("%.4f", sold.amount))
    eq(math.floor(wages.amount), -987654321013, "MP-025 a total beyond 32-bit integers arrives to the dollar")
    assert(math.abs(wages.amount + 987654321012.25) < 0.001, "MP-025 negative, with its cents: " .. string.format("%.4f", wages.amount))
    local amounts = {}
    for _, e in ipairs(received.months[1308].entries) do table.insert(amounts, e.amount) end
    table.sort(amounts)
    eq(#amounts, 3, "MP-025 charges")
    assert(math.abs(amounts[1] + 987654321012.25) < 0.001, "MP-025 a charge beyond 32-bit integers")
    assert(math.abs(amounts[2] - 16777217.37) < 0.001, "MP-025 a charge of 2^24 + 1 dollars: " .. string.format("%.4f", amounts[2]))
    assert(math.abs(amounts[3] - 123456789.5) < 0.001, "MP-025 a charge above 16.7 million")
    """)
    assert not m.stream, "stream not read to the end: %s" % m.stream


@test
def client_copy_belongs_to_its_farm():
    """after a farm switch the client shows nothing of the old farm until the new farm's answer arrives"""
    c = Mod(server=False)
    c.run(r"""
    local l, D = T_listener(), MonthlyExpenseSheetDisplay
    local month = {year = 13, period = 8, types = {}, entries = {}}
    MonthlyExpenseSheet.getType(month, "purchaseFuel", "finance_purchaseFuel", false).amount = -450
    local farmOne = {[1308] = month}
    D.open()
    MESDataEvent.new(1, farmOne):run(T.serverConnection)
    eq(D.getMonths(), farmOne, "MP-022 farm 1's records")
    T_draw(); assert(T_has("- $450"), "MP-022 farm 1's category is drawn")

    g_currentMission.playerFarmId = 2                      -- the player switches farms
    eq(next(D.getMonths()), nil, "MP-026 after a farm switch the old farm's records are gone")
    T_draw()
    assert(not T_has("- $450"), "MP-026 the old farm's category is not drawn after the switch")
    l:update(10000)
    eq(T.serverConnection.sent[#T.serverConnection.sent].farmId, 2, "MP-010 the next request is for the new farm")
    T_draw()
    assert(T_has("Loading from server..."), "MP-026 with a request out the sheet waits for the new farm's answer")
    assert(not T_has("- $450"), "MP-026 the old farm's category is not drawn while waiting")
    local farmTwo = {[1307] = {year = 13, period = 7, types = {}, entries = {}}}
    MESDataEvent.new(2, farmTwo):run(T.serverConnection)
    eq(D.getMonths(), farmTwo, "MP-026 the new farm's answer is shown")
    T_draw(); assert(not T_has("Loading from server..."), "MP-026 no loading text after the new farm's answer")
    g_currentMission.playerFarmId = 1
    eq(next(D.getMonths()), nil, "MP-026 farm 2's records are not shown for farm 1")
    """)


@test
def data_event_only_for_own_farm_on_client():
    """the received records are shown only on a client and only for the player's own farm"""
    c = Mod(server=False)
    c.run(r"""
    local D = MonthlyExpenseSheetDisplay
    local mine = {[1308] = {year = 13, period = 8, types = {}, entries = {}}}
    MESDataEvent.new(2, {[1307] = {year = 13, period = 7, types = {}, entries = {}}}):run(T.serverConnection)
    eq(next(D.getMonths()), nil, "MP-022 another farm's records")
    MESDataEvent.new(1, mine):run(T.serverConnection)
    eq(D.getMonths(), mine, "MP-022 the own farm's records")
    MESDataEvent.new(1, {}):run(T_connection(false, 7))       -- not from the server: ignored
    eq(D.getMonths(), mine, "MP-022 records after an event that did not come from the server")
    T_listener():loadMap("map.i3d")                           -- next map: the old copy is gone
    eq(next(D.getMonths()), nil, "MP-024 records after loading another map")
    """)
    # the server shows its own records, never a received copy
    s = Mod()
    s.run(r"""
    T_money(-5, 1, MoneyType.FUEL)
    MESDataEvent.new(1, {}):run(T_connection(false, 7))
    eq(MonthlyExpenseSheetDisplay.getMonths(), MonthlyExpenseSheet.farms[1], "MP-030 months on the server")
    g_currentMission.playerFarmId = 2
    eq(next(MonthlyExpenseSheetDisplay.getMonths()), nil, "months of a farm without records")
    """)


@test
def client_requests_data_when_opening():
    """a client asks the server when the sheet opens and every 10 s while it is open"""
    c = Mod(server=False)
    c.run(r"""
    local l, D, sent = T_listener(), MonthlyExpenseSheetDisplay, T.serverConnection.sent
    g_currentMission.playerFarmId = 2
    l:update(20000); eq(#sent, 0, "MP-010 requests while the sheet is closed")
    D.open()
    eq(#sent, 1, "MP-010 requests when opening"); eq(getmetatable(sent[1]).__index, MESRequestEvent, "MP-010 class of the request")
    eq(sent[1].farmId, 2, "MP-010 farm of the request")
    T_draw(); assert(T_has("Loading from server..."), "MP-023 no loading text while waiting")
    assert(T_has("Nothing recorded yet. Every money change from now on will show up here."), "no empty text")
    l:update(9999); eq(#sent, 1, "MP-010 requests before the interval is over")
    l:update(2);    eq(#sent, 2, "MP-010 requests after 10 s")
    l:update(5000); eq(#sent, 2, "MP-010 requests in the next interval")

    local month = {year = 13, period = 8, types = {}, entries = {}}
    MonthlyExpenseSheet.getType(month, "purchaseFuel", "finance_purchaseFuel", false).amount = -450
    MESDataEvent.new(2, {[1308] = month}):run(T.serverConnection)
    T_draw()
    assert(not T_has("Loading from server..."), "MP-023 loading text after the answer")
    assert(T_has("Fuel") and T_has("- $450"), "MP-022 the received category is not drawn")
    l:update(10000); eq(#sent, 3, "MP-010 the next request")
    T_draw(); assert(not T_has("Loading from server..."), "MP-023 loading text while waiting for a later answer")
    D.close(); l:update(20000); eq(#sent, 3, "MP-010 requests after closing")
    """)
    # the server never asks
    s = Mod()
    s.run(r"""
    MonthlyExpenseSheetDisplay.open(); T_listener():update(20000)
    eq(#T.serverConnection.sent, 0, "MP-010 requests on the server")
    T_draw(); assert(not T_has("Loading from server..."), "MP-023 loading text on the server")
    """)


# ================================================================ 4. the sheet
@test
def totals_and_category_order():
    """totals per side; categories of one side, biggest first, equal amounts by key"""
    m = Mod()
    m.run(r"""
    local D, R = MonthlyExpenseSheetDisplay, MonthlyExpenseSheet.record
    R(1, -100, "other", "a", 13, 8, 1, 0, 0); R(1, -300, "other", "c", 13, 8, 1, 1, 0); R(1, -300, "other", "b", 13, 8, 1, 2, 0)
    R(1, -1000, "other", "d", 13, 8, 1, 3, 0); R(1, 50, "other", "e", 13, 8, 1, 4, 0); R(1, 2500, "other", "f", 13, 8, 1, 5, 0)
    local month = MonthlyExpenseSheet.farms[1][1308]
    local expenses, income = D.getTotals(month)
    eq(expenses, -1700, "SHEET-040 expenses"); eq(income, 2550, "SHEET-040 income")
    local e0, i0 = D.getTotals(nil); eq(e0 + i0, 0, "SHEET-040 totals without a month")

    local titles = {}
    for _, t in ipairs(D.getCategories(month, false)) do table.insert(titles, t.title) end
    eq(table.concat(titles, ","), "d,b,c,a", "SHEET-030 expense categories")
    titles = {}
    for _, t in ipairs(D.getCategories(month, true)) do table.insert(titles, t.title) end
    eq(table.concat(titles, ","), "f,e", "SHEET-030 income categories")
    eq(#D.getCategories(nil, false), 0, "SHEET-030 categories without a month")
    """)


@test
def money_and_month_formatting():
    """amounts through the game's formatter or the built-in one; month names with a fallback"""
    m = Mod()
    m.run(r"""
    local D = MonthlyExpenseSheetDisplay
    eq(D.formatMoney(-1234.5), "$1235", "SHEET-060 the game's formatter gets the rounded absolute amount")
    eq(D.getMonthName(1, false), "March", "SHEET-024 the game's month name"); eq(D.getMonthName(12, true), "Feb", "SHEET-024 short name")
    g_i18n.formatMoney = nil; g_i18n.formatPeriod = nil
    eq(D.formatMoney(0), "0 $", "SHEET-060 0"); eq(D.formatMoney(999.4), "999 $", "SHEET-060 999.4"); eq(D.formatMoney(999.5), "1,000 $", "SHEET-060 999.5")
    eq(D.formatMoney(-123456), "123,456 $", "SHEET-060 -123456"); eq(D.formatMoney(1234567.2), "1,234,567 $", "SHEET-060 1234567.2")
    eq(D.formatMoney(-12), "12 $", "SHEET-060 -12")
    eq(D.getMonthName(8, false), "October", "SHEET-024 fallback name"); eq(D.getMonthName(8, true), "Oct", "SHEET-024 short fallback name")
    eq(D.getMonthName(13, false), "?", "SHEET-024 period out of range"); eq(D.getMonthName(nil, true), "?", "SHEET-024 no period")
    g_i18n.formatPeriod = function() return "" end
    eq(D.getMonthName(1, true), "Mar", "SHEET-024 fallback when the game gives no name")
    """)


@test
def open_close_and_input_context():
    """opening sets the sheet's own input context with its keys and the mouse cursor; closing gives it all back"""
    m = Mod()
    m.run(r"""
    local l, D = T_listener(), MonthlyExpenseSheetDisplay
    PlayerInputComponent.registerGlobalPlayerActionEvents({})
    eq(T_draw(), 0, "SHEET-016 texts drawn while closed")
    T_press("MES_TOGGLE_SHEET")                                -- Left Alt + M
    eq(T.context, "MES_SHEET", "SHEET-010 SHEET-012 input context"); eq(T.cursor, true, "SHEET-012 mouse cursor")
    for _, action in ipairs({"MENU_BACK", "MES_TOGGLE_SHEET", "PREV", "NEXT", "UD", "LR"}) do
        assert(T.events.MES_SHEET[action] ~= nil, "SHEET-012 " .. action .. " is not registered while the sheet is open")
        eq(T.hidden["MES_SHEET:" .. action], true, "SHEET-015 key help of " .. action)
    end
    eq(T_count(T.events.MES_SHEET), 6, "SHEET-012 actions in the sheet's context")
    eq(T.hidden["PLAYER:MES_TOGGLE_SHEET"], true, "SHEET-015 key help of the toggle action")
    assert(T_draw() > 20 and T.rects > 5, "SHEET-010 the open sheet draws nothing")
    assert(T_has("MONTHLY EXPENSE SHEET"), "SHEET-020 title"); assert(T_has("Farm One   |   Year 13"), "SHEET-020 farm name and year")
    D.open(); eq(T.context, "MES_SHEET", "SHEET-016 context after opening twice")
    T_press("MES_TOGGLE_SHEET")                                -- the same key closes
    eq(T.context, "PLAYER", "SHEET-010 SHEET-012 input context after closing"); eq(T.cursor, false, "SHEET-012 mouse cursor after closing")
    eq(T_draw(), 0, "SHEET-016 texts drawn after closing")
    D.close(); eq(T.context, "PLAYER", "SHEET-016 context after closing twice")

    T_press("MES_TOGGLE_SHEET"); T_press("MENU_BACK")          -- Esc closes
    eq(T.context, "PLAYER", "SHEET-011 input context after Esc")

    -- not over a menu: does not open, and closes when a menu comes up
    g_gui.visible = true; D.toggle()
    eq(T.context, "PLAYER", "SHEET-013 opened over a menu")
    g_gui.visible = false; D.toggle(); l:update(16); eq(T.context, "MES_SHEET", "SHEET-013 open without a menu")
    g_gui.visible = true; l:update(16)
    eq(T.context, "PLAYER", "SHEET-013 still open under a menu"); eq(T_draw(), 0, "SHEET-013 texts drawn under a menu")
    """)


@test
def draw_rows_totals_and_details():
    """what the sheet shows for a month: category rows, last month, totals, and the selected category's charges"""
    m = Mod()
    m.run(r"""
    T_at(13, 7, 1, 8, 0);  T_money(-200, 1, MoneyType.WAGES)
    T_at(13, 8, 3, 9, 5);  T_money(-300, 1, MoneyType.WAGES)
    T_at(13, 8, 3, 9, 30); T_money(-300, 1, MoneyType.WAGES)
    T_at(13, 8, 3, 10, 5); T_money(-1000, 1, MoneyType.FUEL)
    T_at(13, 8, 4, 12, 0); T_money(-1000.4, 1, MoneyType.WAGES)
    MonthlyExpenseSheetDisplay.open()
    T_draw()
    assert(T_has("OCTOBER  -  Year 13"), "SHEET-023 month heading")
    assert(T_has("SEP") and T_has("OCT"), "SHEET-021 month tabs"); assert(T_has("EXPENSES") and T_has("INCOME"), "SHEET-023 side tabs")
    for _, text in ipairs({"Category", "Charges", "Amount", "Last month", "TOTAL EXPENSES", "TOTAL INCOME", "Net for month",
                           "Date / time", "ESC", "Close", "Q / E", "Prev / Next month", "Select category", "Expenses / Income"}) do
        assert(T_has(text), "SHEET-030 SHEET-074 not drawn: " .. text)
    end
    -- rows: Wages (1,600 in 3 charges, 200 last month) above Fuel (1,000 in 1, nothing last month)
    local wages, fuel = T_find("Wages"), T_find("Fuel")
    assert(wages ~= nil and fuel ~= nil, "category rows"); assert(wages.y > fuel.y, "SHEET-030 the bigger category is not on top")
    eq(wages.bold, true, "SHEET-014 SHEET-033 the selected row is bold"); eq(fuel.bold, false, "SHEET-033 other rows are not bold")
    assert(T_has("- $1600") and T_has("- $1000") and T_has("3") and T_has("1"), "SHEET-031 amounts and charges of the rows")
    assert(T_has("$200") and T_has("$0"), "SHEET-031 last month's amounts")
    eq(T_red(T_find("- $1600")), 1, "SHEET-031 expense amounts are orange")
    assert(T_has("- $2600"), "SHEET-040 total expenses"); assert(T_has("+ $0"), "SHEET-040 total income")
    local totals = T_findAll("- $2600")                       -- total expenses, then the net
    eq(#totals, 2, "SHEET-040 total expenses and net"); eq(T_red(totals[1]), 1, "SHEET-040 total expenses are orange")
    eq(T_red(totals[2]), 0.9, "SHEET-040 a negative net is red")
    eq(T_red(T_find("+ $0")), 0.55, "SHEET-040 total income is green")
    -- details of the selected category, newest first, merged charges marked
    assert(T_has("DETAILS: Wages"), "SHEET-050 details title")
    local newest, merged = T_find("Oct 4   12:00"), T_find("Oct 3   09:30   (x2)")
    assert(newest ~= nil and merged ~= nil, "SHEET-050 detail rows"); assert(newest.y > merged.y, "SHEET-050 newest charge is not on top")
    assert(T_has("- $600"), "SHEET-050 amount of the merged charge")
    assert(not T_has("Oct 3   10:05"), "SHEET-050 a charge of another category is in the details")

    T_press("UD", -1)                                          -- down: Fuel
    T_draw()
    assert(T_has("DETAILS: Fuel") and T_has("Oct 3   10:05"), "SHEET-071 details of the second category")
    T_press("LR", 1)                                           -- right: income, nothing there
    T_draw()
    assert(T_has("Nothing recorded this month yet."), "SHEET-034 SHEET-072 empty side"); eq(T_starting("DETAILS: "), nil, "SHEET-050 details of nothing")
    T_money(4000, 1, MoneyType.SOLD_ANIMALS)
    T_draw()
    assert(T_has("Sold Animals") and T_has("+ $4000") and T_has("+ $1400"), "SHEET-040 income row and the month's net")
    eq(T_red(T_find("+ $1400")), 0.55, "SHEET-040 a positive net is green")
    eq(T_red(T_findAll("+ $4000")[1]), 0.55, "SHEET-031 income amounts are green")
    T_press("LR", -1)
    eq(T_details(), "DETAILS: Wages", "SHEET-072 back on the expenses side")
    """)


@test
def change_month_keys():
    """Q / E step through the months that have records"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    R(1, -1, "other", "x", 13, 4, 1, 0, 0); R(1, -1, "other", "x", 13, 6, 1, 0, 0); R(1, -1, "other", "x", 13, 7, 1, 0, 0)
    MonthlyExpenseSheetDisplay.open()                          -- October: nothing recorded yet
    eq(T_heading(), "OCTOBER  -  Year 13", "SHEET-014 month when opening"); assert(T_has("Nothing recorded this month yet."), "SHEET-034 empty month")
    T_press("PREV"); eq(T_heading(), "SEPTEMBER  -  Year 13", "SHEET-070 previous from the empty current month")
    T_press("PREV"); eq(T_heading(), "AUGUST  -  Year 13", "SHEET-070 previous")
    T_press("PREV"); eq(T_heading(), "JUNE  -  Year 13", "SHEET-070 previous skips months without records")
    T_press("PREV"); eq(T_heading(), "JUNE  -  Year 13", "SHEET-070 previous at the oldest month")
    T_press("NEXT"); eq(T_heading(), "AUGUST  -  Year 13", "SHEET-070 next")
    T_press("NEXT"); T_press("NEXT"); eq(T_heading(), "SEPTEMBER  -  Year 13", "SHEET-070 next at the newest month")

    -- an empty month between recorded ones (reached by its tab): steps to its neighbors
    MonthlyExpenseSheetDisplay.close(); T_at(13, 5, 1, 0, 0); MonthlyExpenseSheetDisplay.open()
    T_press("NEXT"); eq(T_heading(), "AUGUST  -  Year 13", "SHEET-070 next from an empty month in between")
    MonthlyExpenseSheetDisplay.close(); MonthlyExpenseSheetDisplay.open()
    T_press("PREV"); eq(T_heading(), "JUNE  -  Year 13", "SHEET-070 previous from an empty month in between")

    -- no records at all: nothing to step to
    g_currentMission.playerFarmId = 2
    T_press("PREV"); T_press("NEXT"); eq(T_heading(), "JUNE  -  Year 13", "SHEET-070 month without any records")
    """)


@test
def change_month_next_from_empty_current_month():
    """E in the current month, which has no records yet, goes to the newest recorded month, not back to the oldest"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    R(1, -1, "other", "x", 13, 4, 1, 0, 0); R(1, -1, "other", "x", 13, 6, 1, 0, 0); R(1, -1, "other", "x", 13, 7, 1, 0, 0)
    MonthlyExpenseSheetDisplay.open()                          -- October, nothing recorded yet
    T_press("NEXT"); eq(T_heading(), "SEPTEMBER  -  Year 13", "SHEET-070 next from the empty current month")
    T_press("NEXT"); eq(T_heading(), "SEPTEMBER  -  Year 13", "SHEET-070 next again")
    T_press("PREV"); eq(T_heading(), "AUGUST  -  Year 13", "SHEET-070 previous after that")
    -- the same with the right arrow of the month tabs
    MonthlyExpenseSheetDisplay.close(); MonthlyExpenseSheetDisplay.open()
    T_draw(); T_click(">"); eq(T_heading(), "SEPTEMBER  -  Year 13", "SHEET-022 SHEET-070 right arrow from the empty current month")
    """)


@test
def month_tabs_window():
    """six month tabs at most, the selected month always among them"""
    m = Mod()
    m.run(r"""
    for period = 1, 10 do MonthlyExpenseSheet.record(1, -1, "other", "x", 13, period, 1, 0, 0) end
    T_at(13, 10, 1, 0, 0)
    MonthlyExpenseSheetDisplay.open()
    local short = {"MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"}
    local function tabs()
        T_draw()
        local shown = {}
        for _, name in ipairs(short) do if T_has(name) then table.insert(shown, name) end end
        return table.concat(shown, " ")
    end
    eq(tabs(), "JUL AUG SEP OCT NOV DEC", "SHEET-021 tabs at the newest month")
    eq(T_red(T_find("DEC")), 0.08, "SHEET-021 the selected tab is highlighted"); eq(T_red(T_find("NOV")), 0.92, "SHEET-021 other tabs")
    eq(T_red(T_find("<")), 0.92, "SHEET-022 < with hidden tabs on the left"); eq(T_red(T_find(">")), 0.59, "SHEET-022 > dimmed at the newest")
    for _ = 1, 4 do T_press("PREV") end
    eq(tabs(), "JUN JUL AUG SEP OCT NOV", "SHEET-021 tabs around August"); eq(T_heading(), "AUGUST  -  Year 13", "SHEET-021 selected month")
    eq(T_red(T_find("<")), 0.92, "SHEET-022 < with tabs hidden on both sides"); eq(T_red(T_find(">")), 0.92, "SHEET-022 > with tabs hidden on both sides")
    for _ = 1, 9 do T_press("PREV") end
    eq(tabs(), "MAR APR MAY JUN JUL AUG", "SHEET-021 tabs at the oldest month")
    eq(T_red(T_find("<")), 0.59, "SHEET-022 < dimmed at the oldest"); eq(T_red(T_find(">")), 0.92, "SHEET-022 > with hidden tabs on the right")
    """)


@test
def category_selection_and_scrolling():
    """up / down move the selection, the list of 14 rows scrolls with it and stops at both ends"""
    m = Mod()
    m.run(r"""
    for i = 1, 20 do MonthlyExpenseSheet.record(1, -i * 10, "other", string.format("Cat %02d", i), 13, 8, 1, i, 0) end
    MonthlyExpenseSheetDisplay.open()
    local function rows()
        T_draw()
        local n, first, last = 0, nil, nil
        for i = 20, 1, -1 do
            local name = string.format("Cat %02d", i)
            if T_has(name) then n = n + 1; first = first or name; last = name end
        end
        return n, first, last
    end
    local n, first, last = rows()
    eq(n, 14, "SHEET-033 rows shown"); eq(first, "Cat 20", "SHEET-033 first row"); eq(last, "Cat 07", "SHEET-033 last row")
    eq(T_scrollBars(), 2, "SHEET-033 scroll bar and its thumb with 20 categories")
    eq(T_starting("DETAILS: "), "DETAILS: Cat 20", "SHEET-014 selected at the start")
    for _ = 1, 13 do T_press("UD", -1) end                      -- down to the last visible row: no scrolling yet
    n, first, last = rows(); eq(first, "Cat 20", "SHEET-033 first row at row 14"); eq(T_starting("DETAILS: "), "DETAILS: Cat 07", "SHEET-071 row 14")
    T_press("UD", -1)
    n, first, last = rows(); eq(n, 14, "SHEET-033 rows after scrolling"); eq(first, "Cat 19", "SHEET-033 first row after scrolling"); eq(last, "Cat 06", "SHEET-033 last row after scrolling")
    for _ = 1, 50 do T_press("UD", -1) end                      -- stops at the last category
    n, first, last = rows(); eq(first, "Cat 14", "SHEET-033 first row at the end"); eq(last, "Cat 01", "SHEET-033 last row at the end")
    eq(T_starting("DETAILS: "), "DETAILS: Cat 01", "SHEET-071 selected at the end")
    for _ = 1, 50 do T_press("UD", 1) end                       -- and back up to the first
    n, first, last = rows(); eq(first, "Cat 20", "SHEET-033 first row back at the top"); eq(T_starting("DETAILS: "), "DETAILS: Cat 20", "SHEET-071 selected at the top")

    -- changing the side or the month starts at the top again
    for _ = 1, 16 do T_press("UD", -1) end
    T_press("LR", 1); T_press("LR", -1)
    n, first = rows(); eq(first, "Cat 20", "SHEET-073 first row after switching sides"); eq(T_starting("DETAILS: "), "DETAILS: Cat 20", "SHEET-073 selected after switching sides")

    -- opening again starts on the expenses side at the top, wherever the sheet was closed
    for _ = 1, 16 do T_press("UD", -1) end
    MonthlyExpenseSheetDisplay.close(); MonthlyExpenseSheetDisplay.open()
    n, first = rows(); eq(first, "Cat 20", "SHEET-014 first row after opening again"); eq(T_details(), "DETAILS: Cat 20", "SHEET-014 selected after opening again")
    T_press("LR", 1); MonthlyExpenseSheetDisplay.close(); MonthlyExpenseSheetDisplay.open()
    eq(T_details(), "DETAILS: Cat 20", "SHEET-014 expenses side after opening again")

    -- 14 categories fit: no scroll bar
    g_currentMission.playerFarmId = 2
    for i = 1, 14 do MonthlyExpenseSheet.record(2, -i, "other", "Few " .. i, 13, 8, 1, i, 0) end
    T_draw(); eq(T_scrollBars(), 0, "SHEET-033 no scroll bar when every category fits")
    """)


@test
def mouse_clicks_hit_what_is_drawn():
    """clicking a drawn row, side tab, month tab or arrow does what it shows; clicks elsewhere do nothing"""
    m = Mod()
    m.run(r"""
    local l = T_listener()
    T_at(13, 6, 1, 8, 0); T_money(-10, 1, MoneyType.FUEL)
    T_at(13, 7, 1, 8, 0); T_money(-20, 1, MoneyType.FUEL)
    T_at(13, 8, 1, 8, 0); T_money(-1000, 1, MoneyType.FUEL); T_money(-600, 1, MoneyType.WAGES); T_money(-5, 1, nil)
    T_money(5000, 1, MoneyType.SOLD_ANIMALS)

    T_draw(); l:mouseEvent(0.5, 0.5, true, false, Input.MOUSE_BUTTON_LEFT)   -- closed: nothing happens
    eq(T.context, "PLAYER", "SHEET-080 a click while closed opens nothing")
    MonthlyExpenseSheetDisplay.open()
    eq(T_details(), "DETAILS: Fuel", "SHEET-014 selected at the start")
    T_click("Wages");           eq(T_details(), "DETAILS: Wages", "SHEET-080 click on the second row")
    T_click("Other");           eq(T_details(), "DETAILS: Other", "SHEET-080 click on the third row")
    local row = T_find("Fuel")
    l:mouseEvent(row.x, row.y, false, true, Input.MOUSE_BUTTON_LEFT)         -- button released: no click
    eq(T_details(), "DETAILS: Other", "SHEET-080 after releasing the button over a row")
    l:mouseEvent(0.01, 0.01, true, false, Input.MOUSE_BUTTON_LEFT)           -- outside the panel
    l:mouseEvent(0.5, 0.2, true, false, Input.MOUSE_BUTTON_LEFT)             -- on the panel, on nothing
    eq(T_details(), "DETAILS: Other", "SHEET-080 after clicks on nothing"); eq(T.context, "MES_SHEET", "SHEET-080 still open")

    T_click("INCOME");   eq(T_details(), "DETAILS: Sold Animals", "SHEET-080 click on INCOME")
    T_click("EXPENSES"); eq(T_details(), "DETAILS: Fuel", "SHEET-080 click on EXPENSES")
    T_click("AUG");      eq(T_heading(), "AUGUST  -  Year 13", "SHEET-080 click on a month tab")
    T_click(">");        eq(T_heading(), "SEPTEMBER  -  Year 13", "SHEET-022 SHEET-080 click on the right arrow")
    T_click("<"); T_click("<"); eq(T_heading(), "AUGUST  -  Year 13", "SHEET-022 SHEET-080 clicks on the left arrow")
    T_click("OCT");      eq(T_heading(), "OCTOBER  -  Year 13", "SHEET-080 click on another month tab")
    """)


@test
def mouse_wheel_scrolls_list_or_details():
    """the wheel over the details scrolls the charges (3 per step, stops at both ends); elsewhere it moves the selection"""
    m = Mod()
    m.run(r"""
    local l = T_listener()
    -- 25 charges of one category, one per hour: 19 fit
    for i = 0, 24 do MonthlyExpenseSheet.record(1, -100 - i, "purchaseFuel", "finance_purchaseFuel", 13, 8, 1 + math.floor(i / 24), i % 24, i) end
    MonthlyExpenseSheet.record(1, -50, "wagePayment", "finance_wagePayment", 13, 8, 1, 3, 0)
    MonthlyExpenseSheetDisplay.open()
    local function shown()
        T_draw()
        local n = 0
        for _, t in ipairs(T.texts) do if t.text:find("^Oct %d   %d%d:%d%d$") then n = n + 1 end end
        return n
    end
    local function wheel(over, button)
        T_draw(); local t = T_find(over)
        l:mouseEvent(t.x, t.y, true, false, button)
    end
    eq(shown(), 19, "SHEET-051 charges shown"); assert(T_has("Oct 2   00:24") and T_has("Oct 1   06:06"), "SHEET-051 newest 19 charges")
    assert(not T_has("Oct 1   05:05"), "SHEET-051 a 20th charge is shown")
    eq(T_scrollBars(), 2, "SHEET-051 scroll bar and its thumb with 25 charges")
    wheel("Date / time", Input.MOUSE_BUTTON_WHEEL_DOWN)
    eq(shown(), 19, "SHEET-081 charges shown after scrolling"); assert(not T_has("Oct 1   22:22") and T_has("Oct 1   21:21"), "SHEET-081 top after one step")
    assert(T_has("Oct 1   03:03") and not T_has("Oct 1   02:02"), "SHEET-081 bottom after one step")
    eq(T_starting("DETAILS: "), "DETAILS: Fuel", "SHEET-081 selection after scrolling the details")
    for _ = 1, 10 do wheel("Date / time", Input.MOUSE_BUTTON_WHEEL_DOWN) end
    eq(shown(), 19, "SHEET-081 charges shown at the end"); assert(T_has("Oct 1   00:00") and T_has("Oct 1   18:18"), "SHEET-081 oldest 19 charges")
    assert(not T_has("Oct 1   19:19"), "SHEET-081 scrolled past the end")
    for _ = 1, 10 do wheel("Date / time", Input.MOUSE_BUTTON_WHEEL_UP) end
    shown(); assert(T_has("Oct 2   00:24"), "SHEET-081 back at the newest charge")

    -- over the category list: the wheel moves the selection, and the details start at the top again
    wheel("Date / time", Input.MOUSE_BUTTON_WHEEL_DOWN)
    wheel("Category", Input.MOUSE_BUTTON_WHEEL_DOWN)
    eq(T_details(), "DETAILS: Wages", "SHEET-081 wheel down over the list"); eq(shown(), 1, "SHEET-081 charges of the other category")
    eq(T_scrollBars(), 0, "SHEET-051 no scroll bar when every charge fits")
    wheel("Category", Input.MOUSE_BUTTON_WHEEL_UP)
    eq(T_details(), "DETAILS: Fuel", "SHEET-081 wheel up over the list"); assert(T_has("Oct 2   00:24"), "SHEET-071 details start at the top")
    wheel("Category", Input.MOUSE_BUTTON_WHEEL_UP)
    eq(T_details(), "DETAILS: Fuel", "SHEET-081 wheel up at the first category")
    """)


# ================================================================ 5. spec coverage: requirements the tests above don't reach
@test
def record_merge_window():
    """a charge merges with the same category in the same day and hour, looking back over the newest 21 charges at most
    and stopping at a charge of another hour"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    R(1, -1, "other", "first", 13, 8, 1, 5, 0)
    for i = 1, 20 do R(1, -1, "other", "t" .. i, 13, 8, 1, 5, i) end
    R(1, -2, "other", "first", 13, 8, 1, 5, 30)               -- "first" is the 21st newest charge: merged
    local month = MonthlyExpenseSheet.farms[1][1308]
    eq(#month.entries, 21, "REC-032 a charge 21st from the end is merged into")
    eq(month.entries[1].amount, -3, "REC-032 merged amount"); eq(month.entries[1].count, 2, "REC-032 merged count")
    eq(month.entries[1].minute, 30, "REC-032 minute of the latest change")
    R(1, -1, "other", "t21", 13, 8, 1, 5, 31)
    R(1, -4, "other", "first", 13, 8, 1, 5, 40)               -- now the 22nd: not looked at
    eq(#month.entries, 23, "REC-032 a charge 22nd from the end is not merged into")
    eq(month.entries[23].amount, -4, "REC-032 the new charge"); eq(month.entries[1].amount, -3, "REC-032 the old charge")

    R(1, -5, "other", "first", 13, 8, 2, 5, 40)               -- same hour, next day
    eq(#month.entries, 24, "REC-033 another day starts a new charge")
    R(1, -1, "other", "a", 13, 8, 3, 7, 0); R(1, -1, "other", "b", 13, 8, 3, 8, 0); R(1, -1, "other", "a", 13, 8, 3, 7, 5)
    eq(#month.entries, 27, "REC-032 the search stops at a charge of another hour")
    eq(month.types["other|first-"].amount, -12, "REC-030 the category's total has every change")
    eq(month.types["other|first-"].count, 4, "REC-030 the category's count has every change")
    """)


@test
def category_animal_sale_by_message():
    """an animal sale event without a husbandry: the animal type named in its message, or the game's money type"""
    m = Mod()
    m.run(r"""
    AnimalSellEvent.run({message = "Excess animals sold - 5 GOAT", price = 300, farmId = 1})
    eq(T_type(1, 1308, "mesSold", "Goats", true).amount, 300, "CAT-022 the animal type named in the message, case ignored")
    AnimalSellEvent.run({message = "Excess animals sold - 5 llama", price = 70, farmId = 1})
    eq(T_type(1, 1308, "soldAnimals", "finance_soldAnimals", true).amount, 70, "CAT-022 no animal named: the game's money type")
    eq(MonthlyExpenseSheet.sellingAnimalType, nil, "CAT-051 marker after the sale")
    -- two animal types named: the first of the game's list (goats before cows), not the first in the message
    eq(MonthlyExpenseSheet.findAnimalType("Sold 2 cow and 3 goat"), g_currentMission.animalSystem.types[1],
        "CAT-022 the first type of the game's list that the message names")
    """)


@test
def category_markers_order():
    """when several sales or payments run at once, income goes to the first marker that applies"""
    m = Mod()
    m.run(r"""
    local M = MonthlyExpenseSheet
    local goat = g_currentMission.animalSystem.types[1]
    local mill = {farmId = 1, activeProductions = {{outputs = {{type = 3, sellDirectly = true}}}}}
    local solar = {configFileName = "solar.xml", spec_incomePerHour = {}, getName = function() return "Solar Panel" end,
                   getOwnerFarmId = function() return 1 end}
    g_currentMission.placeableSystem.placeables = {solar}
    local function pay(amount, fillType, animal, point, placeable)
        M.sellingFillType, M.sellingAnimalType, M.productionPoint, M.incomePlaceable = fillType, animal, point, placeable
        T_money(amount, 1, MoneyType.PROPERTY_INCOME)
        M.clearContext()
    end
    pay(10, 2, goat, mill, solar)
    eq(T_type(1, 1308, "mesSold", "Wheat", true).amount, 10, "CAT-026 a known fill type comes first")
    pay(20, 99, goat, mill, solar)
    eq(T_type(1, 1308, "mesSold", "Goats", true).amount, 20, "CAT-026 then the animal sale")
    pay(30, nil, nil, mill, solar)
    eq(T_type(1, 1308, "mesSold", "Flour", true).amount, 30, "CAT-026 then the production point")
    pay(40, nil, nil, nil, solar)
    eq(T_type(1, 1308, "mesGenerator", "Solar Panel", true).amount, 40, "CAT-026 then the placeable's hourly income")
    eq(T_type(1, 1308, "propertyIncome", "finance_propertyIncome", true), nil, "CAT-026 nothing kept the game's type")

    -- a placeable without a name
    local nameless = {configFileName = "tower.xml", income = 15, spec_incomePerHour = {}, getName = function() return nil end,
                      getOwnerFarmId = function() return 1 end}
    g_currentMission.placeableSystem.placeables = {solar, nameless}
    PlaceableIncomePerHour.onHourChanged(nameless)
    local t = T_type(1, 1308, "mesGenerator", "?", true)
    assert(t ~= nil, "CAT-030 the nameless placeable's income is not listed")
    eq(M.getTypeName(t), "Generator: ?", "CAT-030 name of a placeable without a name")
    """)


@test
def sheet_panel_backdrop_and_header():
    """the panel's size and place, the dimmed screen behind it and the green header (draw calls, 1920 x 1080 layout)"""
    m = Mod()
    m.run(r"""
    MonthlyExpenseSheetDisplay.open(); T_draw()
    local function near(a, b) return math.abs(a - b) < 1e-6 end
    local function is(r, x, y, w, h) return near(r.x, x / 1920) and near(r.y, 1 - (y + h) / 1080) and near(r.w, w / 1920) and near(r.h, h / 1080) end
    local backdrop, panel, header = T.rectList[1], T.rectList[2], T.rectList[3]
    assert(is(backdrop, 0, 0, 1920, 1080), "SHEET-091 the backdrop covers the whole screen")
    eq(backdrop.r + backdrop.g + backdrop.b, 0, "SHEET-091 the backdrop is black"); assert(near(backdrop.a, 0.55), "SHEET-091 the backdrop dims at 55%")
    assert(is(panel, 160, 90, 1600, 900), "SHEET-091 the panel is 1600 x 900, centered")
    assert(is(header, 160, 90, 1600, 60), "SHEET-091 the header is 60 high across the panel's top")
    assert(near(header.r, 0.486) and near(header.g, 0.69) and near(header.b, 0.125) and header.a == 1, "SHEET-091 the header is green")
    """)


@test
def savegame_defaults_and_failures():
    """missing values in the file load as defaults; a file that can't be written or read is reported in the log"""
    path = "C:/savegame1/monthlyExpenseSheet.xml"
    m = Mod(load_map=False)
    m.disk[path] = ET.fromstring(
        '<monthlyExpenseSheet><farm><month><type/><entry/><entry amount="5"/></month></farm></monthlyExpenseSheet>')
    m.run(r"""
    T_listener():loadMap("map.i3d")
    eq(T_count(MonthlyExpenseSheet.farms), 1, "SAVE-022 farms loaded")
    local month = (MonthlyExpenseSheet.farms[1] or {})[101]
    assert(month ~= nil, "SAVE-022 farm 1, year 1, period 1 by default")
    eq(month.year, 1, "SAVE-022 default year"); eq(month.period, 1, "SAVE-022 default period")
    eq(T_count(month.types), 1, "SAVE-022 categories loaded")
    local t = month.types["other|-"]
    assert(t ~= nil, "SAVE-022 a category without values is other money, no title, an expense")
    eq(t.statistic, "other", "SAVE-022 default statistic"); eq(t.title, "", "SAVE-022 default title")
    eq(t.isIncome, false, "SAVE-022 default side"); eq(t.amount, 0, "SAVE-022 default amount"); eq(t.count, 0, "SAVE-022 default count")
    local e1, e2 = month.entries[1], month.entries[2]
    eq(#month.entries, 2, "SAVE-022 charges loaded")
    eq(e1.typeKey, "other|-", "SAVE-022 a charge of amount 0 without its key is an expense")
    eq(e1.day, 1, "SAVE-022 default day"); eq(e1.hour, 0, "SAVE-022 default hour"); eq(e1.minute, 0, "SAVE-022 default minute")
    eq(e1.amount, 0, "SAVE-022 default charge amount"); eq(e1.count, 1, "SAVE-022 default charge count")
    eq(e2.typeKey, "other|+", "SAVE-022 a positive charge without its key is income"); eq(e2.amount, 5, "SAVE-022 charge amount")
    """)

    w = Mod()
    w.lua.globals().createXMLFile = lambda *args: 0
    w.run(r"""
    T_money(-5, 1, MoneyType.FUEL)
    g_currentMission.missionInfo:saveToXMLFile()
    eq(T.saveCalls, 1, "SAVE-024 the game's own save still runs")
    eq(T.log[#T.log], "[MonthlyExpenseSheet] Could not write C:/savegame1/monthlyExpenseSheet.xml", "SAVE-024 log line when writing fails")
    """)
    assert not w.disk, "SAVE-024 a file was written: %s" % list(w.disk)

    r = Mod(load_map=False)
    r.disk[path] = ET.fromstring("<monthlyExpenseSheet/>")
    r.lua.globals().loadXMLFile = lambda *args: 0
    r.run(r"""
    MonthlyExpenseSheet.farms = {junk = true}
    T_listener():loadMap("map.i3d")
    eq(T.log[#T.log], "[MonthlyExpenseSheet] Could not read C:/savegame1/monthlyExpenseSheet.xml", "SAVE-024 log line when reading fails")
    eq(T_count(MonthlyExpenseSheet.farms), 0, "SAVE-024 records after a failed read")
    """)


@test
def moddesc_package():
    """what modDesc.xml declares: name, author, multiplayer, icon, descriptions, the one action and its default keys"""
    assert MOD_DESC.findtext("title/en") == "Monthly Expense Sheet Pro Edition", "MOD-010 title"
    assert MOD_DESC.findtext("author") == "DTM Mods, PropaineX", "MOD-010 author"
    assert MOD_DESC.find("multiplayer").get("supported") == "true", "MOD-010 multiplayer"
    icon = MOD_DESC.findtext("iconFilename")
    assert icon == "icon_MonthlyExpenseSheet.dds" and os.path.isfile(os.path.join(PROJ, icon)), "MOD-010 icon %s" % icon
    for lang in ("en", "de"):
        assert (MOD_DESC.findtext("description/" + lang) or "").strip(), "MOD-010 no description in %s" % lang
    assert ACTIONS == ["MES_TOGGLE_SHEET"], "MOD-012 actions %s" % ACTIONS
    assert TEXTS["input_MES_TOGGLE_SHEET"] == "Open / close Monthly Expense Sheet", "MOD-012 name in the controls"
    bindings = [(b.get("device"), b.get("input"))
                for b in MOD_DESC.findall("inputBinding/actionBinding[@action='MES_TOGGLE_SHEET']/binding")]
    assert bindings == [("KB_MOUSE_DEFAULT", "KEY_lalt KEY_m")], "MOD-012 default bindings %s" % bindings
    empty = sorted(name for name, en in TEXTS.items() if not (en or "").strip())
    assert not empty, "MOD-013 texts without English: %s" % empty


@test
def sheet_arrows_against_last_month():
    """the arrow after a row: up / down against last month, red when bad and green when good, = when about equal"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    -- September (last month) and October (this month)
    R(1, -200, "other", "Up", 13, 7, 1, 0, 0);    R(1, -1600, "other", "Up", 13, 8, 1, 0, 0)
    R(1, -1000, "other", "Down", 13, 7, 1, 1, 0); R(1, -500, "other", "Down", 13, 8, 1, 1, 0)
    R(1, -300, "other", "Same", 13, 7, 1, 2, 0);  R(1, -300.2, "other", "Same", 13, 8, 1, 2, 0)
    R(1, 100, "other", "More", 13, 7, 1, 3, 0);   R(1, 500, "other", "More", 13, 8, 1, 3, 0)
    R(1, 900, "other", "Less", 13, 7, 1, 4, 0);   R(1, 100, "other", "Less", 13, 8, 1, 4, 0)
    -- arrows are 7 stacked bars 2 high and 2 to 14 wide: narrow on top = up; their color tells good from bad
    local function arrows()
        T_draw()
        local list, current = {}, nil
        for _, r in ipairs(T.rectList) do
            if math.abs(r.h - 2 / 1080) < 1e-9 and r.w <= 14 / 1920 + 1e-9 then
                if current == nil or #current == 7 then current = {}; table.insert(list, current) end
                table.insert(current, r)
            end
        end
        local out = {}
        for _, bars in ipairs(list) do
            local isUp = math.abs(bars[1].w - 2 / 1920) < 1e-9
            local red = math.floor(bars[1].r * 100 + 0.5) / 100
            table.insert(out, (isUp and "up " or "down ") .. (red == 0.9 and "red" or red == 0.55 and "green" or tostring(red)))
        end
        return table.concat(out, ", ")
    end
    MonthlyExpenseSheetDisplay.open()
    eq(arrows(), "up red, down green", "SHEET-032 expenses: more is red, less is green")
    assert(T_has("="), "SHEET-032 = when within 0.5 of last month")
    T_press("LR", 1)
    eq(arrows(), "up green, down red", "SHEET-032 income: more is green, less is red")
    assert(not T_has("="), "SHEET-032 no = on the income side")
    """)


@test
def sheet_selection_after_fewer_categories():
    """when the selected row is gone (fewer categories after new data), the last category is selected"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    R(1, -300, "other", "A", 13, 8, 1, 0, 0); R(1, -200, "other", "B", 13, 8, 1, 1, 0); R(1, -100, "other", "C", 13, 8, 1, 2, 0)
    MonthlyExpenseSheetDisplay.open()
    T_press("UD", -1); T_press("UD", -1)
    eq(T_details(), "DETAILS: C", "the third row is selected")
    MonthlyExpenseSheet.farms[1][1308].types["other|C-"] = nil
    eq(T_details(), "DETAILS: B", "SHEET-035 the last category after the selected one is gone")
    T_press("UD", 1)
    eq(T_details(), "DETAILS: A", "SHEET-035 the selection goes on from there")
    """)


@test
def sheet_month_change_resets_selection():
    """changing the month (key or tab) selects the first category again"""
    m = Mod()
    m.run(r"""
    local R = MonthlyExpenseSheet.record
    for _, period in ipairs({7, 8}) do
        R(1, -300, "other", "A", 13, period, 1, 0, 0); R(1, -200, "other", "B", 13, period, 1, 1, 0)
    end
    MonthlyExpenseSheetDisplay.open()
    T_press("UD", -1); eq(T_details(), "DETAILS: B", "the second row is selected")
    T_press("PREV"); eq(T_heading(), "SEPTEMBER  -  Year 13", "previous month")
    eq(T_details(), "DETAILS: A", "SHEET-073 first category after the month key")
    T_press("UD", -1); T_click("OCT"); eq(T_heading(), "OCTOBER  -  Year 13", "month tab")
    eq(T_details(), "DETAILS: A", "SHEET-073 first category after a month tab")
    """)


# ---------------------------------------------------------------- runner
def main():
    failed = 0
    for func in TESTS:
        try:
            func()
        except Exception as ex:                    # LuaError, AssertionError or an error in a stub
            failed += 1
            print("FAIL  %s: %s" % (func.__name__, (str(ex).strip().splitlines() or [type(ex).__name__])[0]))
            if "-v" in sys.argv:
                traceback.print_exc()
            continue
        print("ok    %s" % func.__name__)
    print("%d tests: %d passed, %d failed - %s"
          % (len(TESTS), len(TESTS) - failed, failed, "FAILED" if failed else "ALL OK"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
