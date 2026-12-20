// Run once on our offline listen server. Later respawns use normal TF2 logic.
if (GetMapName() != "cp_process_f12") return
IncludeScript("gl_choice",getroottable())
::GLJoining <- false
::GLEntered <- false
// TF2's noclip command always toggles, even when passed a zero.
::GLWalk <- function() {
    local p=GetListenServerHost()
    if (p!=null && p.GetMoveType()==8) SendToConsole("noclip")
    // Reset the first bright atrium frames after a jump out of dark spawn.
    // Let the map's own HDR metering take over once it has settled.
    if (p!=null) {
        SendToConsole("mat_force_tonemap_scale 0.5")
        ::GLCall(p,1.8,"mat_force_tonemap_scale 0")
    }
}
::GLCall <- function(p,t,cmd) {
    EntFireByHandle(p,"RunScriptCode","SendToConsole(\"" + cmd + "\")",t,p,p)
}
::GLEnter <- function(p) {
    if (::GLEntered || p == null || p.GetTeam() < 2 || p.GetPlayerClass() <= 0) return
    ::GLEntered = true
    printl("GL_CHARACTER team=" + p.GetTeam() + " class=" + p.GetPlayerClass() + " hp=" + p.GetHealth())
    SendToConsole(::GLTeam == 3 ? "exec gl_blue" : "exec gl_red")
    SendToConsole("exec gl_arrive")
    // Keep an unattended practice round on this map.
    EntFire("team_round_timer","Pause","",0.5,p)
}
::GLEvents <- {
    function OnGameEvent_player_activate(event) {
        local p=GetPlayerFromUserID(event.userid)
        if (p==null || ::GLJoining) return
        ::GLJoining=true
        printl("GL_PLAYER_READY")
        EntFireByHandle(p,"RunScriptCode","self.ForceChangeTeam(::GLTeam, false)",0.65,p,p)
        ::GLCall(p,1.15,"join_class " + ::GLClass)
    }
    function OnGameEvent_player_spawn(event) {
        if (::GLEntered) return
        local p=GetPlayerFromUserID(event.userid)
        if (p==null || p.GetPlayerClass()<=0 || p.GetTeam()<2) return
        printl("GL_SPAWN class=" + p.GetPlayerClass() + " hp=" + p.GetHealth())
        ::GLCall(p,1.30,"mp_waitingforplayers_cancel 1")
        EntFireByHandle(p,"RunScriptCode","::GLEnter(self)",2.6,p,p)
    }
}
__CollectGameEventCallbacks(GLEvents)
printl("GL_SESSION_LOADED")
