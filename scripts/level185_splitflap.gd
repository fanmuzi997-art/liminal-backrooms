extends RefCounted

## Level 185 split-flap destination board canonical data & column layout.
## Source: https://backrooms-wiki.wikidot.com/level-185 (CC BY-SA 3.0, Greggita Mahayfaio).
##
## 38 character cells per row (larger, legible Solari flaps):
##   [0..2]   Platform (3 cells, e.g. "-10".."20")
##   [3]      blank gap (1 cell)
##   [4..8]   Arrival HH:MM (5 cells; past times still shown per footnote 4)
##   [9]      blank gap (1 cell)
##   [10..31] Terminus level name (22 cells; "The Endless City" omitted per story lore)
##   [32]     blank gap (1 cell)
##   [33..37] Departure HH:MM (5 cells)

const COLS := 38
const ROWS := 20

const PLAT_C0 := 0
const PLAT_N := 3
const ARR_C0 := 4
const ARR_N := 5
const DEST_C0 := 10
const DEST_N := 22
const DEP_C0 := 33
const DEP_N := 5

const CALIBRATION_POS: Array[int] = [15]
const CALIBRATION_NEG: Array[int] = [4]


static func _pad(s: String, n: int, left: bool = false) -> String:
	s = s.substr(0, n)
	while s.length() < n:
		if left:
			s = " " + s
		else:
			s += " "
	return s


static func rows_positive() -> Array:
	var raw := [
		["1", "11:15", "CAMP", "11:41"],
		["2", "11:04", "REDWORLD", "11:28"],
		["3", "10:52", "SUBLIMITY", "11:20"],
		["4", "11:19", "MEMORY FOUNDRY", "11:38"],
		["5", "11:08", "SILENT SOUNDS", "11:45"],
		["6", "11:02", "FUTURISTIC HALLS", "11:22"],
		["7", "11:17", "AURORA LIMINALIS", "11:52"],
		["8", "10:58", "130 SINKHOLE ST.", "11:36"],
		["9", "11:21", "M1ND IS S0FTWAR3", "11:56"],
		["10", "10:40", "THE PROGRESSIVE DECAY", "11:09"],
		["11", "11:11", "SALVAGED SEABOARD", "11:47"],
		["12", "11:24", "THE LOOPING BASEMENT", "12:00"],
		["13", "10:49", "PROTECTED CAVERNS", "11:26"],
		["14", "11:27", "THE INFINITE VALLEY", "11:59"],
		["15", "11:13", "BOILING DESERT", "11:50"],
		["16", "11:29", "LUKEWARM HOTEL", "11:57"],
		["17", "11:12", "SUBCARRIER", "11:28"],
		["18", "11:31", "STORMSTONE KEEP", "12:04"],
		["19", "11:18", "WELCOME TO THE DESERT", "11:54"],
		["20", "11:34", "PORT OF MISGIVINGS", "12:08"],
	]
	return _to_rows(raw)


static func rows_negative() -> Array:
	var raw := [
		["-1", "11:21", "CAMP", "11:46"],
		["-2", "10:22", "FIELD OF WHEAT", "10:44"],
		["-3", "11:14", "LUKEWARM HOTEL", "11:42"],
		["-4", "11:03", "THE LOOPING BASEMENT", "11:31"],
		["-5", "11:25", "AURORA LIMINALIS", "11:53"],
		["-6", "11:12", "STORMSTONE KEEP", "11:37"],
		["-7", "10:58", "REDWORLD", "11:28"],
		["-8", "11:30", "PORT OF MISGIVINGS", "12:02"],
		["-9", "11:19", "SUBLIMITY", "11:48"],
		["-10", "11:49", "DEAD END", "12:15"],
		["-11", "11:24", "FUTURISTIC HALLS", "11:55"],
		["-12", "11:05", "CLEAN SEWERS", "11:35"],
		["-13", "11:27", "WELCOME TO THE DESERT", "11:58"],
		["-14", "11:11", "SUBCARRIER", "11:43"],
		["-15", "11:32", "M1ND IS S0FTWAR3", "12:06"],
		["-16", "11:20", "SILENT SOUNDS", "11:51"],
		["-17", "11:50", "TO BE AT SEA", "12:19"],
		["-18", "11:23", "BOILING DESERT", "11:49"],
		["-19", "11:36", "PROTECTED CAVERNS", "12:11"],
		["-20", "11:29", "DESCENT", "11:57"],
	]
	return _to_rows(raw)


static func _to_rows(raw: Array) -> Array:
	var out: Array = []
	for e in raw:
		out.append({"p": e[0], "arr": e[1], "dest": e[2], "dep": e[3]})
	return out


static func format_line(row: Dictionary) -> String:
	var p := _pad(String(row["p"]), PLAT_N, true)
	var a := _pad(String(row["arr"]), ARR_N, false)
	var d := _pad(String(row["dest"]), DEST_N, false)
	var dep := _pad(String(row["dep"]), DEP_N, false)
	return p + " " + a + " " + d + " " + dep


static func calibration_rows(is_positive: bool) -> Array:
	return CALIBRATION_POS if is_positive else CALIBRATION_NEG


static func format_clock_text(d: Dictionary) -> String:
	var months := ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
	var mon_idx := clampi(int(d.get("month", 1)) - 1, 0, 11)
	return "%02d %s %04d   %02d:%02d:%02d" % [
		int(d.get("day", 1)), months[mon_idx], int(d.get("year", 2026)),
		int(d.get("hour", 11)), int(d.get("minute", 30)), int(d.get("second", 0)),
	]
