# IMPORTS ==========
from flask import *
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv
import os
from services import dpp


# CONFIGS ==========
load_dotenv()
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.secret_key = os.getenv("FLASK_KEY", "temp")
socketio = SocketIO(app, max_http_buffer_size=10485760)


# ROUTES ==========
@app.route("/")
def init_landing():
    return render_template("index.html")

@app.route("/build")
def init_build():
    agents_dict = dpp.read_agents_data_from_json()
    # add line to get first round of suggestions and pass to build.html
    session.clear()
    session["agents_selected"] = []
    session["map"] = "abyss"
    return render_template("build.html", agents_dict=agents_dict)

@app.route("/compare")
def init_compare():
    agents_dict = dpp.read_agents_data_from_json()
    return render_template("compare.html", agents_dict=agents_dict, current_comp=session["agents_selected"])
    

# PAGE UPDATES ==========
def emit_comp_stats():
    # Send full comp stats to the requesting client; empty dict clears stale stats
    comp = session["agents_selected"]
    full_comp_stats = dpp.get_comp_stats(comp, session["map"]) if len(comp) == 5 else {}
    emit("build_comp_stats_sent", full_comp_stats)

@socketio.on("build_agent_selected")
def add_agent_to_comp(agent: str):
    if agent not in session["agents_selected"]:
        session["agents_selected"].append(agent)
        agent_suggestions = dpp.get_suggestions(session["agents_selected"], session["map"])
        emit("build_agents_suggestions_sent", agent_suggestions)
        emit_comp_stats()

@socketio.on("build_agent_removed")
def remove_agent_from_comp(agent: str):
    if agent in session["agents_selected"]:
        session["agents_selected"].remove(agent)
        agent_suggestions = dpp.get_suggestions(session["agents_selected"], session["map"])
        emit("build_agents_suggestions_sent", agent_suggestions)
        emit_comp_stats()

@socketio.on("build_map_selected")
def update_build_map(map_name: str):
    session["map"] = str(map_name).lower()
    agent_suggestions = dpp.get_suggestions(session["agents_selected"], session["map"])
    socketio.emit("build_agents_suggestions_sent", agent_suggestions)
    emit_comp_stats()

@socketio.on("compare_map_selected")
def update_stat_data(map: str):
    res_dict = dpp.create_all_agents_pickrate_winrate_dict(map)
    socketio.emit("map_data_sent", res_dict)


if __name__ == "__main__":
    socketio.run(app, debug=True)