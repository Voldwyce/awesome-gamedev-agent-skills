extends Node
## Game playtest autoload: scripted steps and remote control.
## It does nothing unless the game is started with
##   godot --path <project> -- --playtest=<scenario.json>        (run a list of steps)
##   godot --path <project> -- --playtest-control=<port>         (receive steps one at a time over TCP, loopback only)
## Steps:
##   {"scene": "res://levels/one.tscn"}         change scene
##   {"wait": 1.5}                              wait seconds
##   {"action": "jump", "hold": 0.2}            press an Input Map action
##   {"key": "W", "hold": 1.0}                  press a key
##   {"click": [640, 360], "button": "left"}    click at window coordinates
##   {"move": [400, 300]}                       move the mouse
##   {"screenshot": "start"}                    save a PNG
##   {"expect": "/root/Main/Player"}            fail unless the node exists
##   {"call": "/root/Main", "method": "start", "args": []}   call a method (its return value goes to the report as "value")
##   {"call": "/root/Main/Player", "method": "held", "equals": "key"}   and fail unless it returns that
##   {"tune": {"player.jump": 600}}             change live-tuning values (needs a Tune autoload)
##   {"get": "/root/Main/Player", "props": ["position", "health"]}   read properties
##   {"actions": true}                          list the Input Map actions
##   {"log": "text"}                            mark the report
##   {"quit": true}                             finish
##   {"lit": [x, y, z], "min": 0.3}             brightness (0-1) of the pixel where that 3D point lands: fails below "min"
##                                              (or above "max"); "min_increase": 0.15 requires it to rise by that much
##                                              since the last measurement of the same point (a lamp turning on must show)
##   {"overlaps": true, "margin": 0.01}         objects passing through each other: moving physics bodies against the
##                                              rest, and the boxes of nodes in the "check_overlaps" group against each other
##   {"sound": "drawer", "within": 0.5}         an audio stream with that name must start playing after the previous step
## Performance: every frame is timed (after "warmup" seconds, and outside screenshot steps) and reported under
## "performance": average FPS, lowest FPS in any second, slowest 1 %, hitches over 33 ms with the step they happened in,
## and the per-frame maximum of draw calls, objects and triangles, which does not depend on what else uses the GPU.

var _out_dir := ""
var _report := {"steps": [], "failures": [], "fps": [], "screenshots": []}
var _t0 := 0
var _server: TCPServer = null
var _peer: StreamPeerTCP = null
var _buffer := ""
var _busy := false
# rendimiento
var _calentamiento := 3.0
var _medir := false
var _pausa := false
var _ultimo_us := 0
var _frames := 0
var _suma_ms := 0.0
var _peor_ms := 0.0
var _hist := PackedInt32Array()   # fotogramas por cada 0,25 ms (hasta 250 ms)
var _segundos := {}                # segundo -> fotogramas
var _tirones: Array = []
var _paso := ""
var _paso_t := 0.0
var _dibujo := {"llamadas": 0, "objetos": 0, "triangulos": 0}   # máximo por fotograma (no depende de la GPU)
var _paso_anterior_t := 0.0
# sonido
var _audios: Array = []
var _audios_t := -1.0
var _sonando := {}
var _sonidos: Array = []
var _brillos := {}   # punto -> último brillo medido


func _ready() -> void:
	var scenario_path := ""
	var control_port := 0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--playtest="):
			scenario_path = arg.substr("--playtest=".length())
		elif arg.begins_with("--playtest-control="):
			control_port = int(arg.substr("--playtest-control=".length()))
		elif arg.begins_with("--playtest-out="):
			_out_dir = arg.substr("--playtest-out=".length())
		elif arg.begins_with("--playtest-screen="):
			_colocar_ventana.call_deferred(arg.substr("--playtest-screen=".length()))
		elif arg == "--playtest-free-mouse":
			_soltar_raton()
			get_tree().process_frame.connect(_soltar_raton)
	if scenario_path.is_empty() and control_port == 0:
		set_process(false)
		return
	process_mode = Node.PROCESS_MODE_ALWAYS
	_t0 = Time.get_ticks_msec()
	if control_port > 0:
		if _out_dir.is_empty():
			_out_dir = OS.get_user_data_dir().path_join("game_playtest")
		DirAccess.make_dir_recursive_absolute(_out_dir)
		_server = TCPServer.new()
		var err := _server.listen(control_port, "127.0.0.1")
		print("GAME_PLAYTEST_CONTROL listening=%d err=%d" % [control_port, err])
		return
	set_process(false)
	var f := FileAccess.open(scenario_path, FileAccess.READ)
	if f == null:
		push_error("GAME_PLAYTEST cannot open " + scenario_path)
		get_tree().quit(2)
		return
	var data = JSON.parse_string(f.get_as_text())
	if typeof(data) != TYPE_DICTIONARY:
		push_error("GAME_PLAYTEST invalid scenario")
		get_tree().quit(2)
		return
	_out_dir = data.get("out_dir", scenario_path.get_base_dir())
	DirAccess.make_dir_recursive_absolute(_out_dir)
	_calentamiento = float(data.get("budget", {}).get("warmup", 3.0))
	_hist.resize(1000)
	if data.get("free_mouse", false):
		# El juego puede capturar el ratón (1ª persona): en una prueba eso deja a quien usa el PC sin
		# ratón. Lo soltamos cada fotograma; los pasos entran con parse_input_event y no lo necesitan.
		_soltar_raton()
		get_tree().process_frame.connect(_soltar_raton)
	get_tree().process_frame.connect(_cada_fotograma)
	print("GAME_PLAYTEST start")
	_run.call_deferred(data.get("steps", []))


# ------------------------------------------------------------------ modo control (TCP, una línea JSON por paso)
func _process(_delta: float) -> void:
	if _server == null:
		return
	if _peer == null and _server.is_connection_available():
		_peer = _server.take_connection()
	if _peer == null or _busy:
		return
	_peer.poll()
	if _peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		_peer = null
		return
	var n := _peer.get_available_bytes()
	if n > 0:
		_buffer += _peer.get_utf8_string(n)
	var nl := _buffer.find("\n")
	if nl >= 0:
		var line := _buffer.substr(0, nl)
		_buffer = _buffer.substr(nl + 1)
		_handle(line)


func _handle(line: String) -> void:
	_busy = true
	var step = JSON.parse_string(line)
	var res: Dictionary = {"ok": false, "msg": "invalid JSON"}
	if typeof(step) == TYPE_DICTIONARY:
		res = await _exec(step)
	res["t"] = _now()
	res["fps"] = Engine.get_frames_per_second()
	if _peer:
		_peer.put_data((JSON.stringify(res) + "\n").to_utf8_buffer())
	_busy = false
	if typeof(step) == TYPE_DICTIONARY and step.has("quit"):
		get_tree().quit(0)


# ------------------------------------------------------------------ rendimiento y sonidos, en cada fotograma
func _cada_fotograma() -> void:
	var ahora := Time.get_ticks_usec()
	var t := _now()
	if _ultimo_us > 0 and t >= _calentamiento and not _pausa:
		var ms := (ahora - _ultimo_us) / 1000.0
		_frames += 1
		_suma_ms += ms
		_peor_ms = maxf(_peor_ms, ms)
		_hist[mini(int(ms * 4.0), _hist.size() - 1)] += 1
		var s := int(t)
		_segundos[s] = _segundos.get(s, 0) + 1
		if ms > 33.3 and _tirones.size() < 200:
			_tirones.append({"t": snappedf(t, 0.01), "ms": snappedf(ms, 0.1), "step": _paso})
		for k in [["llamadas", Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME],
				["objetos", Performance.RENDER_TOTAL_OBJECTS_IN_FRAME],
				["triangulos", Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME]]:
			_dibujo[k[0]] = maxi(_dibujo[k[0]], int(Performance.get_monitor(k[1])))
	_ultimo_us = ahora
	_vigilar_audio(t)


func _vigilar_audio(t: float) -> void:
	if t - _audios_t > 0.5:   # la lista de reproductores se refresca dos veces por segundo
		_audios_t = t
		_audios.clear()
		for clase in ["AudioStreamPlayer", "AudioStreamPlayer2D", "AudioStreamPlayer3D"]:
			_audios.append_array(get_tree().root.find_children("*", clase, true, false))
	for a in _audios:
		if not is_instance_valid(a):
			continue
		var id: int = a.get_instance_id()
		var suena: bool = a.playing
		if suena and not _sonando.get(id, false):
			var ruta: String = a.stream.resource_path if a.stream else ""
			if a.stream is AudioStreamRandomizer and a.stream.streams_count > 0 and a.stream.get_stream(0):
				ruta = a.stream.get_stream(0).resource_path
			if _sonidos.size() < 500:
				_sonidos.append({"t": snappedf(t, 0.01), "node": str(a.name), "stream": ruta, "step": _paso})
		_sonando[id] = suena


func _resumen_rendimiento() -> Dictionary:
	if _frames == 0:
		return {"frames": 0}
	var segundos := _segundos.keys()
	segundos.sort()
	var por_segundo: Array = []
	for i in range(1, segundos.size() - 1):   # sin el primero y el último (incompletos)
		por_segundo.append(_segundos[segundos[i]])
	var objetivo := int(ceil(_frames * 0.99))   # el 1 % de fotogramas más lentos empieza aquí
	var acum := 0
	var p99 := 0.0
	for i in _hist.size():
		acum += _hist[i]
		if acum >= objetivo:
			p99 = (i + 1) / 4.0
			break
	return {"frames": _frames, "fps_average": snappedf(1000.0 * _frames / _suma_ms, 0.1),
		"fps_min": por_segundo.min() if por_segundo.size() > 0 else null,
		"fps_1pc": snappedf(1000.0 / p99, 0.1) if p99 > 0.0 else null,
		"worst_ms": snappedf(_peor_ms, 0.1), "hitches": _tirones.size(), "hitch_list": _tirones,
		"warmup": _calentamiento, "draw_calls": _dibujo["llamadas"], "objects_drawn": _dibujo["objetos"],
		"triangles_drawn": _dibujo["triangulos"]}


# ------------------------------------------------------------------ modo escenario
func _now() -> float:
	return (Time.get_ticks_msec() - _t0) / 1000.0


func _send_action(action: String, pressed: bool) -> void:
	var ev := InputEventAction.new()
	ev.action = action
	ev.pressed = pressed
	ev.strength = 1.0 if pressed else 0.0
	Input.parse_input_event(ev)


## JSON has one number type, so 2 arrives as 2.0: compare numbers by value, everything else by its text form.
func _same(a, b) -> bool:
	var numeric := [TYPE_INT, TYPE_FLOAT]
	if typeof(a) in numeric and typeof(b) in numeric:
		return is_equal_approx(float(a), float(b))
	return var_to_str(a) == var_to_str(b)


func _hold(seconds: float) -> void:
	await get_tree().create_timer(max(seconds, 0.05), true, false, true).timeout


func _run(steps: Array) -> void:
	await get_tree().process_frame
	for raw in steps:
		if typeof(raw) != TYPE_DICTIONARY:
			continue
		var step: Dictionary = raw
		if step.has("quit"):
			break
		_paso_anterior_t = _paso_t
		_paso_t = _now()
		_paso = JSON.stringify(step).left(80)
		var r: Dictionary = await _exec(step)
		var entrada := {"t": _now(), "step": step, "ok": r.get("ok", false), "msg": r.get("msg", "")}
		if r.has("value"):
			entrada["value"] = r["value"]
		_report["steps"].append(entrada)
		if not r.get("ok", false):
			_report["failures"].append({"t": _now(), "step": step, "msg": r.get("msg", "")})
			print("GAME_PLAYTEST fail ", r.get("msg", ""))
	_finish()


func _exec(step: Dictionary) -> Dictionary:
	if step.has("scene"):
		var err := get_tree().change_scene_to_file(step["scene"])
		await get_tree().process_frame
		await get_tree().process_frame
		return {"ok": err == OK, "msg": "change_scene %s" % err}
	if step.has("wait"):
		await _hold(float(step["wait"]))
		return {"ok": true}
	if step.has("action"):
		if not InputMap.has_action(step["action"]):
			return {"ok": false, "msg": "no such action " + str(step["action"])}
		# Through the input queue, not Input.action_press(): a press made from a timer callback lands after the
		# game's _process for that frame, so is_action_just_pressed() never saw it.
		_send_action(step["action"], true)
		await _hold(float(step.get("hold", 0.1)))
		_send_action(step["action"], false)
		await get_tree().process_frame
		return {"ok": true}
	if step.has("key"):
		var code := OS.find_keycode_from_string(str(step["key"]))
		if code == KEY_NONE:
			return {"ok": false, "msg": "unknown key " + str(step["key"])}
		_key(code, true)
		await _hold(float(step.get("hold", 0.1)))
		_key(code, false)
		return {"ok": true}
	if step.has("move"):
		var m := InputEventMouseMotion.new()
		m.position = Vector2(step["move"][0], step["move"][1])
		Input.parse_input_event(m)
		return {"ok": true}
	if step.has("click"):
		var pos := Vector2(step["click"][0], step["click"][1])
		var btn := MOUSE_BUTTON_RIGHT if step.get("button", "left") == "right" else MOUSE_BUTTON_LEFT
		for pressed in [true, false]:
			var e := InputEventMouseButton.new()
			e.position = pos
			e.button_index = btn
			e.pressed = pressed
			Input.parse_input_event(e)
			await get_tree().process_frame
		return {"ok": true}
	if step.has("screenshot"):
		_pausa = true   # leer la imagen de la GPU para un fotograma: no cuenta como tirón del juego
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var path := _out_dir.path_join("%02d_%s.png" % [_report["screenshots"].size(), step["screenshot"]])
		var err := img.save_png(path)
		_report["screenshots"].append(path)
		_report["fps"].append({"t": _now(), "fps": Engine.get_frames_per_second()})
		await get_tree().process_frame
		_ultimo_us = Time.get_ticks_usec()
		_pausa = false
		return {"ok": err == OK, "msg": path, "path": path}
	if step.has("lit"):
		return await _iluminado(step)
	if step.has("overlaps"):
		return await _solapes(step)
	if step.has("sound"):
		var nombre := str(step["sound"]).to_lower()
		var limite := _now() + float(step.get("within", 0.5))
		while true:
			for s in _sonidos:
				if s["t"] >= _paso_anterior_t and (nombre in s["stream"].to_lower() or nombre in s["nodo"].to_lower()):
					return {"ok": true, "value": s}
			if _now() >= limite:
				break
			await get_tree().process_frame
		var oidos := _sonidos.filter(func(s): return s["t"] >= _paso_anterior_t).map(func(s): return s["stream"].get_file())
		return {"ok": false, "value": oidos, "msg": "'%s' did not play (played: %s)" % [step["sound"], ", ".join(oidos) if oidos else "nothing"]}
	if step.has("expect"):
		var found := get_tree().root.get_node_or_null(NodePath(step["expect"])) != null
		return {"ok": found, "msg": "" if found else "no such node " + str(step["expect"])}
	if step.has("tune"):
		var t := get_tree().root.get_node_or_null("Tune")
		if t == null:
			return {"ok": false, "msg": "there is no Tune autoload in this project"}
		for k in step["tune"]:
			t.set_value(k, step["tune"][k])
		return {"ok": true, "msg": ""}
	if step.has("call"):
		var n := get_tree().root.get_node_or_null(NodePath(step["call"]))
		if n == null or not n.has_method(step.get("method", "")):
			return {"ok": false, "msg": "cannot call %s.%s" % [step["call"], step.get("method", "")]}
		var ret = n.callv(step["method"], step.get("args", []))
		if step.has("equals") and not _same(ret, step["equals"]):
			return {"ok": false, "value": var_to_str(ret),
				"msg": "%s.%s returned %s, expected %s" % [step["call"], step["method"], var_to_str(ret), var_to_str(step["equals"])]}
		return {"ok": true, "value": var_to_str(ret)}
	if step.has("get"):
		var node := get_tree().root.get_node_or_null(NodePath(step["get"]))
		if node == null:
			return {"ok": false, "msg": "no such node " + str(step["get"])}
		var vals := {}
		for p in step.get("props", []):
			vals[p] = var_to_str(node.get(p))
		return {"ok": true, "value": vals}
	if step.has("actions"):
		var names := []
		for a in InputMap.get_actions():
			if not str(a).begins_with("ui_"):
				names.append(str(a))
		return {"ok": true, "value": names}
	if step.has("log"):
		print("GAME_PLAYTEST log ", step["log"])
		return {"ok": true}
	if step.has("quit"):
		return {"ok": true}
	return {"ok": false, "msg": "unknown step"}


func _iluminado(step: Dictionary) -> Dictionary:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return {"ok": false, "msg": "there is no 3D camera"}
	var p := Vector3(step["lit"][0], step["lit"][1], step["lit"][2])
	if cam.is_position_behind(p):
		return {"ok": false, "msg": "point %s is behind the camera" % p}
	_pausa = true
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	await get_tree().process_frame
	_ultimo_us = Time.get_ticks_usec()
	_pausa = false
	var c := cam.unproject_position(p)
	var suma := 0.0
	var n := 0
	for dy in range(-3, 4):
		for dx in range(-3, 4):
			var x := int(c.x) + dx
			var y := int(c.y) + dy
			if x >= 0 and y >= 0 and x < img.get_width() and y < img.get_height():
				var col := img.get_pixel(x, y)
				suma += 0.2126 * col.r + 0.7152 * col.g + 0.0722 * col.b
				n += 1
	if n == 0:
		return {"ok": false, "msg": "point %s is off screen" % p}
	var brillo := snappedf(suma / n, 0.001)
	var antes = _brillos.get(str(p))
	_brillos[str(p)] = brillo
	if step.has("min_increase"):
		if antes == null:
			return {"ok": false, "value": brillo, "msg": "min_increase without an earlier measurement at %s" % p}
		if brillo - antes < float(step["min_increase"]):
			return {"ok": false, "value": brillo, "msg": "light at %s only rises from %s to %s (needs at least %s)" % [p, antes, brillo, step["min_increase"]]}
	if step.has("min") and brillo < float(step["min"]):
		return {"ok": false, "value": brillo, "msg": "too dark at %s: %s (minimum %s)" % [p, brillo, step["min"]]}
	if step.has("max") and brillo > float(step["max"]):
		return {"ok": false, "value": brillo, "msg": "too bright at %s: %s (maximum %s)" % [p, brillo, step["max"]]}
	return {"ok": true, "value": brillo}


func _solapes(step: Dictionary) -> Dictionary:
	await get_tree().physics_frame
	await get_tree().physics_frame
	var margen := float(step.get("margin", 0.01))
	var hallados: Array = []
	var espacio := get_viewport().world_3d.direct_space_state
	# 1) lo que se mueve (cuerpos rígidos y personajes) contra todo lo demás
	for b in get_tree().root.find_children("*", "PhysicsBody3D", true, false):
		if not (b is RigidBody3D or b is CharacterBody3D):
			continue
		for cs in b.find_children("*", "CollisionShape3D", false, false):
			if cs.shape == null or cs.disabled:
				continue
			var q := PhysicsShapeQueryParameters3D.new()
			q.shape = cs.shape
			q.transform = cs.global_transform
			q.collision_mask = b.collision_mask
			q.exclude = [b.get_rid()]
			var puntos := espacio.collide_shape(q, 16)
			var hondo := 0.0
			for i in range(0, puntos.size() - 1, 2):
				hondo = maxf(hondo, puntos[i].distance_to(puntos[i + 1]))
			if hondo > margen:
				var otro := espacio.get_rest_info(q)
				var con := ""
				if otro.has("collider_id"):
					var o := instance_from_id(otro["collider_id"])
					con = str(o.get_path()) if o is Node else ""
				hallados.append({"node": str(b.get_path()), "with": con, "depth": snappedf(hondo, 0.001)})
	# 2) cajas de lo que no tiene colisión (cortinas contra muebles…), solo entre los nodos del grupo
	var grupo := get_tree().get_nodes_in_group(str(step.get("group", "check_overlaps")))
	var cajas: Array = []
	for n in grupo:
		cajas.append(_caja_global(n))
	for i in grupo.size():
		for j in range(i + 1, grupo.size()):
			var inter: AABB = cajas[i].intersection(cajas[j])
			if inter.size.x > margen and inter.size.y > margen and inter.size.z > margen:
				hallados.append({"node": str(grupo[i].get_path()), "with": str(grupo[j].get_path()),
					"depth": snappedf(minf(inter.size.x, minf(inter.size.y, inter.size.z)), 0.001)})
	if hallados.is_empty():
		return {"ok": true, "value": []}
	return {"ok": false, "value": hallados, "msg": "%d overlaps (first: %s with %s)" % [hallados.size(), hallados[0]["node"], hallados[0]["with"]]}


func _caja_global(n: Node) -> AABB:
	var total := AABB()
	var primero := true
	var mallas: Array = n.find_children("*", "VisualInstance3D", true, false)
	if n is VisualInstance3D:
		mallas.append(n)
	for m in mallas:
		var b: AABB = m.global_transform * m.get_aabb()
		total = b if primero else total.merge(b)
		primero = false
	return total


## Mueve la ventana a la esquina de abajo a la derecha de la pantalla elegida ("vertical": la primera en vertical
## que no sea la principal; "principal"; o un número). Si es más ancha que la pantalla, lo que sobra queda fuera del
## escritorio, no encima de otra pantalla. Se hace desde dentro porque Godot no abre la ventana fuera de la pantalla.
func _colocar_ventana(pref: String) -> void:
	await get_tree().process_frame
	var n := DisplayServer.get_screen_count()
	var elegida := DisplayServer.get_primary_screen()
	if pref.is_valid_int():
		elegida = clampi(int(pref), 0, n - 1)
	elif pref == "vertical":
		for i in n:
			var t := DisplayServer.screen_get_size(i)
			if i != DisplayServer.get_primary_screen() and t.y > t.x:
				elegida = i
				break
	var r := DisplayServer.screen_get_usable_rect(elegida)
	var w := get_window().size
	var x := r.position.x + r.size.x - w.x - (10 if w.x + 10 <= r.size.x else 0)
	var y := maxi(r.position.y, r.position.y + r.size.y - w.y - 60)
	get_window().position = Vector2i(x, y)


func _soltar_raton() -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_VISIBLE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _key(code: Key, pressed: bool) -> void:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = pressed
	Input.parse_input_event(e)


func _finish() -> void:
	_report["seconds"] = _now()
	_report["performance"] = _resumen_rendimiento()
	_report["sounds"] = _sonidos
	var f := FileAccess.open(_out_dir.path_join("report.json"), FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(_report, "  "))
		f.close()
	print("GAME_PLAYTEST done failures=%d" % _report["failures"].size())
	get_tree().quit(1 if _report["failures"].size() > 0 else 0)
