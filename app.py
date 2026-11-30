# IMPORTS ==========
from flask import *
from flask_socketio import SocketIO
from services import dpp


# CONFIGS ==========
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.secret_key = "bac_test_1130"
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
    return render_template("build.html", agents_dict=agents_dict)

@app.route("/compare")
def init_compare():
    agents_dict = dpp.read_agents_data_from_json()
    return render_template("compare.html", agents_dict=agents_dict)
    

# PAGE UPDATES ==========
@socketio.on("agent_selected")
def add_agent_to_comp(agent: str):
    print(agent)
    if agent not in session["agents_selected"]:
        session["agents_selected"].append(agent)
    print(session["agents_selected"])

@socketio.on("agent_removed")
def remove_agent_from_comp(agent: str):
    print(agent)
    if agent in session["agents_selected"]:
        session["agents_selected"].remove(agent)
    print(session["agents_selected"])

@socketio.on("map_selected")
def update_stat_data(map: str):
    res_dict = dpp.create_all_agents_pickrate_winrate_dict(map)
    socketio.emit("map_data_sent", res_dict)


if __name__ == "__main__":
    socketio.run(app, debug=True)