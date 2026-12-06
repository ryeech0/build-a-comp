# IMPORTS ==========
import pandas as pd
import numpy as np
import json
from pathlib import Path
import heapq


# CONSTANTS ==========
BASE_DIR = Path(__file__).resolve().parent.parent
MIN_SAMPLES = 5 # Minimum matching comps before backing off to fewer chosen agents


# FILE READ FUNCTIONS ==========
def read_json_to_df(path: str) -> pd.DataFrame:
    with open(path, "r+") as f:
        data = json.load(f)
        data_df = pd.json_normalize(data, sep="_")
        return data_df

def read_json_to_dict(path: str):
    with open(path, "r+") as f:
        data = json.load(f)
        return data

def read_agents_data_from_json():
    agents_json_path = BASE_DIR / "resources" / "agents.json"
    with open(agents_json_path, "r+") as f:
        agents_dict = json.load(f)
        return agents_dict

def read_map_df(map: str) -> pd.DataFrame:
    path = BASE_DIR / "resources" / (map + ".json")
    return read_json_to_df(path)


# DATA PROCESSING FUNCTIONS ==========
def get_agents_list():
    agents_dict = read_agents_data_from_json()
    return list(agents_dict.keys())

def get_agent_pickrate(agent: str, map: str):
    agents_usage_json_path = BASE_DIR / "resources" / "agent_usage_pct.json"
    df = read_json_to_df(agents_usage_json_path)
    agent_col = map + "_" + agent
    agent_pickrate_npfloat = df[agent_col][0] # Returns an npfloat
    return agent_pickrate_npfloat.item() # Returns the float value instead of the npfloat

def get_all_agent_pickrates(map: str):
    # Get list of all available agents
    agents = get_agents_list()
    agent_pick_pct_dict = {}

    # Get pickrates of all agents on specific map
    for agent in agents:
        agent_pick_pct_dict[agent] = get_agent_pickrate(agent, map)
    
    return agent_pick_pct_dict

def get_map_pickrates(map: str) -> dict:
    # Read the usage file once and return {agent: pickrate} for the map
    df = read_json_to_df(BASE_DIR / "resources" / "agent_usage_pct.json")
    pickrates = {}
    for agent in get_agents_list():
        agent_col = map + "_" + agent
        pickrates[agent] = float(df[agent_col][0]) if agent_col in df.columns else 0.0
    return pickrates

def get_agent_block_name(agent):
    data = read_agents_data_from_json()
    return data[agent]["block_name"]

def get_agent_class(agent):
    data = read_agents_data_from_json()
    return data[agent]["class"]

def get_agent_archetypes(agent):
    data = read_agents_data_from_json()
    return data[agent]["archetype"]

def calculate_agent_winrate(agent: str, map: str):
    # Get shrunken df for the agent on the map specifically
    df = read_map_df(map)
    agent_col = "agent_picks_" + agent
    shrunken_df = df.loc[df[agent_col] == True, ["match_code", "result", agent_col]]

    # Get percentages
    wins = 0
    losses = 0
    for result, picked in zip(shrunken_df["result"], shrunken_df[agent_col]):
        if result == "win" and picked:
            wins += 1
        elif result == "loss" and picked:
            losses += 1

    # In case the agent hasn't been picked at all on the map, return 0
    if wins + losses == 0:
        return 0.0

    # Calculate percentage
    pct = wins / (wins + losses)
    return pct

def calculate_all_agents_winrates(map: str):
    # Get list of all available agents
    agents = get_agents_list()
    agents_win_pct_dict = {}

    # Get win% of all agents on the map
    for agent in agents:
        agents_win_pct_dict[agent] = calculate_agent_winrate(agent, map)
    
    return agents_win_pct_dict

def calculate_agent_non_mirror_winrate(agent: str, map:str):
    # Get shrunken df for the agent on the map specifically
    df = read_map_df(map)
    agent_col = "agent_picks_" + agent
    shrunken_df = df.loc[df[agent_col] == True, ["match_code", "result", agent_col]]
    # Delete records where the agent is picked by BOTH teams (i.e. matching match_code)
    shrunken_df = shrunken_df.drop_duplicates(subset="match_code", keep=False)
    # Get percentages
    wins = 0
    losses = 0
    for result, picked in zip(shrunken_df["result"], shrunken_df[agent_col]):
        if result == "win" and picked:
            wins += 1
        elif result == "loss" and picked:
            losses += 1

    # In case the agent hasn't been picked at all on the map, return 0
    if wins + losses == 0:
        return 0.0

    # Calculate percentage
    pct = wins / (wins + losses)
    return pct

def calculate_all_agents_non_mirror_winrates(map: str):
    # Get list of all available agents
    agents = get_agents_list()
    agents_nmwr_dict = {}

    # Get win% of all agents on the map
    for agent in agents:
        agents_nmwr_dict[agent] = calculate_agent_non_mirror_winrate(agent, map)
    
    return agents_nmwr_dict

def create_all_agents_pickrate_winrate_dict(map: str):
    res_dict = {}
    agent_pickrates = get_all_agent_pickrates(map)
    agent_winrates = calculate_all_agents_winrates(map)
    agent_nmwr = calculate_all_agents_non_mirror_winrates(map)
    agents_list = get_agents_list()
    for agent in agents_list:
        res_dict[agent] = {
            "pickrate": agent_pickrates[agent], 
            "winrate": agent_winrates[agent],
            "nmwr": agent_nmwr[agent]
        }
    return res_dict


# BUILD PAGE FUNCTIONS ==========
def filter_comps_with_agents(df: pd.DataFrame, chosen: list, results_matter=False) -> pd.DataFrame:
    # Keep only comps (rows) that contain EVERY chosen agent
    mask = pd.Series(True, index=df.index)
    for agent in chosen:
        agent_col = "agent_picks_" + agent
        if agent_col not in df.columns:
            # Agent never recorded on this map -> no comp can match
            return df.iloc[0:0]
        mask &= df[agent_col] == True
    filtered_df = df[mask]
    if results_matter:
        filtered_df = filtered_df[filtered_df["result"] == "win"]
    return filtered_df

def count_co_picks(chosen_df: pd.DataFrame, chosen: list, agents_list: list) -> dict:
    # For each agent not already chosen, count how many of the filtered comps include it
    counts = {}
    for agent in agents_list:
        if agent in chosen:
            continue
        agent_col = "agent_picks_" + agent
        if agent_col in chosen_df.columns:
            counts[agent] = int(chosen_df[agent_col].eq(True).sum())
        else:
            counts[agent] = 0
    return counts

def calculate_agents_pickrates_given_current_comp(current_comp: list, map: str, results_matter=False):
    map_df = read_map_df(map)
    chosen_df = filter_comps_with_agents(map_df, current_comp, results_matter)
    total_comps = len(chosen_df)
    agent_picks_dict = count_co_picks(chosen_df, current_comp, agents_list=get_agents_list())
    cond_agent_pickrates_dict = {}
    if total_comps == 0:
        return cond_agent_pickrates_dict
    for agent, count in agent_picks_dict.items():
        cond_agent_pickrates_dict[agent] = count / total_comps
    return cond_agent_pickrates_dict

def calculate_map_pickrate_of_current_comp(current_comp: list, map: str, results_matter=False):
    map_df = read_map_df(map)
    chosen_df = filter_comps_with_agents(map_df, current_comp, results_matter)
    return len(chosen_df) / len(map_df)

def fix_agents_pickrates_given_current_comp(agents_pickrates: dict, current_comp_map_pickrate: float):
    if agents_pickrates:
        for agent, pickrate in agents_pickrates.items():
            agents_pickrates[agent] = pickrate / current_comp_map_pickrate
        return agents_pickrates
    return None

def get_highest_pickrate_agents(map: str, n: int, data: dict):
    pickrates_dict = data
    most_picked_tupL = heapq.nlargest(n, pickrates_dict.items(), key=lambda item: item[1])
    most_picked_agents_data = {agent_tup[0]: get_agent_archetypes(agent_tup[0]) for agent_tup in most_picked_tupL}
    return most_picked_agents_data

def get_suggestions(comp: list, map: str, n: int = 4, results_matter=False) -> dict:
    # Use top 4 picked agents if there are no agents selected currently
    if len(comp) == 0:
        return get_highest_pickrate_agents(map, 4, get_map_pickrates(map))
    else:
        other_agents_pickrates_data = fix_agents_pickrates_given_current_comp(
            calculate_agents_pickrates_given_current_comp(comp, map, results_matter),
            calculate_map_pickrate_of_current_comp(comp, map, results_matter)
        )
        print(other_agents_pickrates_data)
        top_4_data = get_highest_pickrate_agents(map, 4, other_agents_pickrates_data)
        return top_4_data

def get_first_four_suggestions(last_chosen: str, map: str):
    # Kept for backward compatibility; prefer get_suggestions(comp, map)
    return get_suggestions([last_chosen], map, n=4)

def get_role_coverage(agents_selected: list[str]):
    pass

def calculate_comp_compatibility_score(agents: list):
    pass


# FOR TESTING ONLY ==========
def main():
    # print(calculate_all_agents_non_mirror_winrates("summit"))
    # print(calculate_all_agents_winrates("summit"))
    # print(calculate_next_likely_agents("yoru", "abyss"))
    # print(calculate_next_likely_agents("viper", "corrode"))
    # print(calculate_next_likely_agents("viper", "corrode", results_matter=True))
    print(get_suggestions(["yoru", "waylay"], "abyss"))
    print("======")
    print(get_suggestions(["cypher"], "lotus"))
    print("======")
    print(get_suggestions([], "sunset"))

if __name__ == "__main__":
    main()