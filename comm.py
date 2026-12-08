"""The ROS 2 node diagram on the Implementation page, as two SVGs from one description: wide and stacked (phones).
It is complete without JavaScript. site.js moves messages along the paths marked data-e and lights the boxes marked data-p."""

def text(x, y, s, cls, anchor="start", extra=""): return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}"{extra}>{s}</text>'
def rect(x, y, w, h, cls, r=7): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" class="{cls}"/>'
def part(pid, x, y, w, h, body, cls="bx"): return f'<g data-p="{pid}" class="part">{rect(x, y, w, h, cls)}{body}</g>'
def state(x, y, pid, on): return f'<g data-s="{pid}" class="state{" on" if on else ""}"><circle cx="{x + 4}" cy="{y - 4}" r="4"/>{text(x + 13, y, "on" if on else "off", "sb")}</g>'

def arm(x, y, k):
    """A plain drawing of the arm in its start pose. The two links turn during the move to the start."""
    return (f'<g transform="translate({x} {y}) scale({k})" class="armpic"><path d="M-20 0h40M0 0v-12" class="base"/><g data-arm="1"><path d="M0-14V-92" class="link"/>'
            f'<g data-arm="2"><path d="M0-92H54V-70" class="link"/><path d="M47-66v-3h14v3M47-66v11M61-66v11" class="grip"/><circle cx="54" cy="-92" r="4.500"/><circle cx="0" cy="-92" r="5.500"/></g><circle cx="0" cy="-14" r="5.500"/></g></g>')

def edges(E, mid):
    """E: id, drawn path, arrow heads (e = end, b = both), travelled path if it differs."""
    out = ""
    for e in E:
        i, d, heads = e[:3]; go = e[3] if len(e) > 3 else None
        m = {"e": f' marker-end="url(#{mid})"', "b": f' marker-end="url(#{mid})" marker-start="url(#{mid})"', "": ""}[heads]
        out += f'<path d="{d}" class="edge{" thin" if i in ("cm1", "cm2", "zero", "wd") else ""}" data-e="{i}"{m}/>' + (f'<path d="{go}" class="go" data-go="{i}"/>' if go else "")
    return out

LABEL = ("Diagram of the ROS 2 nodes. Our node, pid_gravity_hardware, holds the latest joint reading, the controller, the safety layer, a watchdog and the run sequence. "
         "Joint readings come from the robot through the joint_state_broadcaster on the topic joint_states, 500 a second. Commands go to the forward_velocity_controller, 100 a second, and on to the robot. "
         "The service switch_controller of the controller_manager changes which controller is on. The action follow_joint_trajectory of the scaled_joint_trajectory_controller moves the arm to the start.")
def head(W, H, mid, cls): return f'<svg class="comm-map {cls}" viewBox="0 0 {W} {H}" role="img" aria-label="{LABEL}"><defs><marker id="{mid}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse" markerUnits="userSpaceOnUse"><path d="M0 .5 7.500 4 0 7.500Z" class="tip-arrow"/></marker></defs>'

def lab(e, body): return f'<g data-l="{e}" class="lab">{body}</g>'

def wide():
    s = head(820, 446, "aw", "w") + rect(0, 0, 684, 446, "fr", 12) + rect(704, 0, 116, 446, "fr", 12)
    s += text(14, 21, "Lab computer", "fl") + text(718, 21, "Robot", "fl")
    # our node
    s += rect(12, 32, 238, 402, "own", 10) + text(24, 53, "/pid_gravity_hardware", "nm big") + text(24, 70, "Our ROS 2 node", "sb")
    s += part("read", 24, 82, 214, 50, text(36, 103, "Latest joint reading", "tt") + text(36, 121, "Six angles and six speeds", "sb"))
    s += part("ctrl", 24, 151, 214, 54, text(36, 174, "MPC", "tt ctl", extra=' data-name=""') + text(36, 193, "Answers with six joint speeds", "sb", extra=' data-sub=""'), "bx cbx")
    s += part("safe", 24, 224, 214, 50, text(36, 245, "Safety layer", "tt") + text(36, 263, "Checks and limits the answer", "sb"))
    s += part("wdog", 24, 284, 214, 28, text(36, 303, "Watchdog thread", "tt"))
    s += part("run", 24, 322, 214, 102, text(36, 342, "Run sequence", "tt") + "".join(text(36, 361 + 17 * i, f"{i + 1}&#160; {t}", "sb", extra=f' data-step="{i}"') for i, t in enumerate(("Move to the start", "Switch the controller", "Track the path", "Stop and switch back"))))
    # the driver's nodes
    s += rect(446, 32, 226, 402, "grp", 10) + text(456, 53, "UR driver", "tt") + text(456, 70, "Its ROS 2 nodes", "sb")
    s += part("jsb", 456, 82, 206, 50, text(465, 103, "/joint_state_broadcaster", "nm") + text(465, 121, "Publishes the readings", "sb"))
    s += part("fvc", 456, 224, 206, 50, text(465, 244, "/forward_velocity_controller", "nm") + state(465, 263, "fvc", True))
    s += part("cm", 456, 302, 206, 48, text(465, 322, "/controller_manager", "nm") + text(465, 340, "Turns the others on and off", "sb"))
    s += part("jtc", 456, 366, 206, 60, text(465, 383, "/scaled_joint_trajectory", "nm") + text(465, 397, "_controller", "nm") + state(465, 416, "jtc", False))
    # the robot
    s += part("bot", 714, 32, 96, 402, text(724, 53, "UR7e", "tt") + text(724, 70, "Control box", "sb") + text(724, 85, "and arm", "sb") + arm(741, 312, 0.95))
    s += edges([("js1", "M714 107H664", "e"), ("js2", "M456 107H240", "e"), ("in1", "M131 133V149", "e"), ("in2", "M131 206V222", "e"), ("cmd", "M239 249H454", "e"), ("out", "M663 249H712", "e"),
                ("wd", "M239 298H244", "", "M232 298H244V249H454"), ("zero", "M239 328H244V252", "", "M232 328H244V249H454"), ("srv", "M241 337H453", "b"), ("act", "M241 399H453", "b"), ("drv", "M663 399H712", "e"),
                ("cm1", "M559 301V276", "e"), ("cm2", "M559 351V364", "e")], "aw")
    for e, y, name, kind in (("js2", 107, ("/joint_states",), "Topic, 500 Hz"), ("cmd", 249, ("/forward_velocity_controller", "/commands"), "Topic, 100 Hz"), ("srv", 337, ("&#8230;/switch_controller",), "Service"), ("act", 399, ("&#8230;/follow_joint_trajectory",), "Action")):
        s += lab(e, "".join(text(348, y - 9 - 14 * (len(name) - 1 - i), n, "nm", "middle") for i, n in enumerate(name)) + text(348, y + 18, kind, "sb", "middle"))
    return s + '<g class="dots-layer" aria-hidden="true"></g></svg>'

def tall():
    s = head(304, 636, "at", "t") + rect(0, 0, 304, 516, "fr", 10) + text(10, 18, "Lab computer", "fl")
    # our node
    s += rect(6, 28, 292, 212, "own", 9) + text(16, 50, "/pid_gravity_hardware", "nm big") + text(288, 50, "our node", "sb", "end")
    s += part("read", 14, 62, 84, 54, text(22, 84, "Latest", "tt") + text(22, 101, "reading", "tt"))
    s += part("ctrl", 110, 62, 84, 54, text(118, 84, "MPC", "tt ctl", extra=' data-name=""') + text(118, 101, "controller", "sb", extra=' data-sub=""'), "bx cbx")
    s += part("safe", 206, 62, 84, 54, text(214, 84, "Safety", "tt") + text(214, 101, "layer", "tt"))
    s += part("wdog", 150, 130, 112, 28, text(160, 149, "Watchdog", "tt"))
    s += part("run", 44, 172, 218, 56, text(54, 192, "Run sequence", "tt") + "".join(text(x, 213, t, "sb", extra=f' data-step="{i}"') for i, (x, t) in enumerate(((54, "Move"), (104, "Switch"), (160, "Track"), (212, "Stop")))))
    # the driver's nodes
    s += rect(6, 296, 292, 212, "grp", 9) + text(34, 316, "UR driver", "tt")
    s += part("jsb", 12, 326, 114, 58, text(20, 346, "/joint_state", "nm") + text(20, 360, "_broadcaster", "nm"))
    s += part("fvc", 166, 326, 126, 58, text(173, 344, "/forward_velocity", "nm") + text(173, 358, "_controller", "nm") + state(173, 376, "fvc", True))
    s += part("cm", 34, 430, 106, 70, text(42, 453, "/controller", "nm") + text(42, 467, "_manager", "nm"))
    s += part("jtc", 152, 430, 118, 70, text(160, 449, "/scaled_joint", "nm") + text(160, 463, "_trajectory", "nm") + text(160, 477, "_controller", "nm") + state(160, 494, "jtc", False))
    # the robot
    s += rect(0, 536, 304, 100, "fr", 10) + part("bot", 6, 542, 292, 88, text(34, 566, "UR7e", "tt") + text(34, 584, "Control box and arm", "sb") + arm(196, 622, 0.68))
    s += edges([("js1", "M22 542V386", "e"), ("js2", "M22 326V118", "e"), ("in1", "M99 89H108", "e"), ("in2", "M195 89H204", "e"), ("cmd", "M280 117V324", "e"), ("out", "M280 385V540", "e"),
                ("wd", "M263 144H280", "", "M240 144H280V324"), ("zero", "M263 186H280", "", "M240 186H280V324"), ("srv", "M138 231V404H88V427", "b"), ("act", "M154 231V404H210V427", "b"), ("drv", "M210 501V540", "e")], "at")
    s += lab("js2", text(31, 264, "/joint_states", "nm") + text(31, 280, "Topic, 500 Hz", "sb")) + lab("cmd", text(271, 264, "&#8230;/commands", "nm", "end") + text(271, 280, "Topic, 100 Hz", "sb", "end"))
    s += lab("srv", text(128, 399, "Service", "sb", "end")) + lab("act", text(166, 399, "Action", "sb"))
    return s + '<g class="dots-layer" aria-hidden="true"></g></svg>'

def diagram(): return wide() + tall()
