# IMPORTS ==========
import pandas as pd
import json
from pathlib import Path
import heapq


# CONSTANTS ==========
BASE_DIR = Path(__file__).resolve().parent.parent


# FILE READ FUNCTIONS ==========
def read_json_to_df(path: str) -> pd.DataFrame:
    with open(path, "r") as f:
        data = json.load(f)
        data_df = pd.json_normalize(data, sep="_")
        return data_df

def read_json_to_dict(path: str):
    with open(path, "r") as f:
        data = json.load(f)
        return data

def read_agents_data_from_json():
    agents_json_path = BASE_DIR / "resources" / "agents.json"
    with open(agents_json_path, "r") as f:
        agents_dict = json.load(f)
        return agents_dict

def read_map_df(map: str) -> pd.DataFrame:
    path = BASE_DIR / "resources" / (map + ".json")
    return read_json_to_df(path)


# DATA PROCESSING FUNCTIONS ==========
def get_agents_list():
    agents_dict = read_agents_data_from_json()
    return list(agents_dict.keys())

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
    df = read_map_df(map)

    if f"agent_picks_{agent}" not in df.columns:
        return 0

    agent_df = df[df[f"agent_picks_{agent}"]]
    results = agent_df["result"].value_counts()
    wins = results.get("win", 0)
    losses = results.get("loss", 0)
    total = wins + losses
    return wins / total if total > 0 else 0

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
    if agent_col not in df.columns:
        return 0.0

    # Keep only matches where the agent was picked
    shrunken_df = df.loc[df[agent_col], ["match_code", "result"]]

    # Remove mirrored picks
    shrunken_df = shrunken_df.drop_duplicates(
        subset="match_code",
        keep=False
    )

    # Count wins and losses
    results = shrunken_df["result"].value_counts()
    wins = results.get("win", 0)
    losses = results.get("loss", 0)
    total = wins + losses
    return wins / total if total > 0 else 0.0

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
    agent_pickrates = get_map_pickrates(map)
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
def filter_comps_with_agents(df: pd.DataFrame, chosen: list) -> pd.DataFrame:
    # Keep only comps (rows) that contain EVERY chosen agent
    mask = pd.Series(True, index=df.index)
    for agent in chosen:
        agent_col = "agent_picks_" + agent
        if agent_col not in df.columns:
            return df.iloc[0:0]
        mask &= df[agent_col].eq(True)
    return df[mask]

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

def calculate_agents_pickrates_given_current_comp(current_comp: list, map_df: pd.DataFrame):
    # map_df = read_map_df(map)
    chosen_df = filter_comps_with_agents(map_df, current_comp)
    total_comps = len(chosen_df)

    if total_comps == 0:
        return {}
    
    agent_picks_dict = count_co_picks(chosen_df, current_comp, agents_list=get_agents_list())
    return {
        agent: count / total_comps
        for agent, count in agent_picks_dict.items()
    }

def calculate_lift(conditional_pickrates: dict, map_pickrates: dict) -> dict:
    lift_dict = {}
    for agent, conditional_rate in conditional_pickrates.items():
        map_rate = map_pickrates.get(agent, 0)
        if map_rate > 0:
            lift_dict[agent] = conditional_rate / map_rate
        else:
            lift_dict[agent] = 0
    return lift_dict

def calculate_bayesian_winrate(wins: int, matches: int, prior_wr: float, alpha: int = 20) -> float:
    if matches == 0:
        return prior_wr
    return (wins + alpha * prior_wr) / (matches + alpha)

def calculate_winrate_stats(comps_df: pd.DataFrame, prior_wr: float, alpha: int = 20) -> dict:
    total_matches = len(comps_df)
    if total_matches == 0:
        return {
            "wins": 0,
            "matches": 0,
            "raw_winrate": 0,
            "adjusted_winrate": prior_wr
        }
    
    wins = int((comps_df["result"] == "win").sum())
    raw_winrate = wins / total_matches
    adjusted_winrate = calculate_bayesian_winrate(wins, total_matches, prior_wr, alpha)
    return {
        "wins": wins,
        "matches": total_matches,
        "raw_winrate": raw_winrate,
        "adjusted_winrate": adjusted_winrate
    }

def calculate_conditional_winrate_improvement(current_comp_df: pd.DataFrame, candidate_comp_df: pd.DataFrame, prior_wr: float, alpha: int = 20) -> float:
    current_stats = calculate_winrate_stats(
        current_comp_df, prior_wr, alpha
    )
    candidate_stats = calculate_winrate_stats(
        candidate_comp_df, prior_wr, alpha
    )
    return (
        candidate_stats["adjusted_winrate"]
        - current_stats["adjusted_winrate"]
    )


def get_highest_pickrate_agents(map: str, n: int, data: dict):
    pickrates_dict = data
    most_picked_tupL = heapq.nlargest(n, pickrates_dict.items(), key=lambda item: item[1])
    most_picked_agents_data = {agent_tup[0]: get_agent_archetypes(agent_tup[0]) for agent_tup in most_picked_tupL}
    return most_picked_agents_data

def calculate_role_coverage(comp: list,agent_roles: dict) -> float:
    roles = {
        agent_roles[agent]
        for agent in comp
        if agent in agent_roles
    }
    return len(roles) / 4

def calculate_utility_coverage(comp: list, agent_utilities: dict, all_utilities: list) -> float:
    covered_utilities = set()
    for agent in comp:
        covered_utilities.update(
            agent_utilities.get(agent, [])
        )
    return len(covered_utilities.intersection(all_utilities)) / len(all_utilities) if all_utilities else 0

def calculate_candidate_statistics(
    current_comp: list, 
    map: str,
    agent_roles: dict = None,
    agent_utilities: dict = None,
    all_utilities: list = None,
    alpha: int = 20
) -> dict:
    map_df = read_map_df(map)
    if map_df.empty:
        return {}

    # General map win rate (Bayesian prior)
    map_wins = int((map_df["result"] == "win").sum())
    prior_wr = map_wins / len(map_df)

    # Compositions containing the current selection
    current_comp_df = filter_comps_with_agents(
        map_df, current_comp
    )

    if current_comp_df.empty:
        return {}

    # Calculate conditional pick rates and lift
    conditional_rates = calculate_agents_pickrates_given_current_comp(
        current_comp, map_df
    )

    map_rates = get_map_pickrates(map)

    lift_dict = calculate_lift(
        conditional_rates, map_rates
    )

    # Baseline performance of the current composition
    baseline_stats = calculate_winrate_stats(
        current_comp_df, prior_wr, alpha
    )

    results = {}
    for agent in get_agents_list():
        if agent in current_comp:
            continue
        agent_col = "agent_picks_" + agent
        if agent_col not in map_df.columns:
            continue

        # Find compositions containing current selection + candidate
        candidate_comp = current_comp + [agent]
        candidate_df = filter_comps_with_agents(
            map_df, candidate_comp
        )
        support = len(candidate_df)

        # Performance statistics
        win_stats = calculate_winrate_stats(
            candidate_df, prior_wr, alpha
        )
        win_improvement = (
            win_stats["adjusted_winrate"]
            - baseline_stats["adjusted_winrate"]
        )

        # Composition quality
        role_coverage = None
        utility_coverage = None

        if agent_roles is not None:
            role_coverage = calculate_role_coverage(
                candidate_comp, agent_roles
            )

        if agent_utilities is not None and all_utilities is not None:
            utility_coverage = calculate_utility_coverage(
                candidate_comp,
                agent_utilities,
                all_utilities
            )

        results[agent] = {
            "conditional_pick_rate": conditional_rates.get(agent, 0),
            "map_pick_rate": map_rates.get(agent, 0),
            "lift": lift_dict.get(agent, 0),
            "support": support,
            "wins": win_stats["wins"],
            "raw_winrate": win_stats["raw_winrate"],
            "adjusted_winrate": win_stats["adjusted_winrate"],
            "winrate_improvement": win_improvement,
            "role_coverage": role_coverage,
            "utility_coverage": utility_coverage
        }

    return results

def get_suggestions(comp: list, map: str, n: int = 4) -> dict:
    # No agents selected: use general map pick rates
    if len(comp) == 0:
        return get_highest_pickrate_agents(
            map, n, get_map_pickrates(map)
        )

    # Calculate statistics for all candidate agents
    stats = calculate_candidate_statistics(
        current_comp=comp,
        map=map
    )
    for agent, stat_dict in stats.items():
        print(agent + ": ")
        print(stat_dict)

    # Rank candidates by conditional pick rate
    ranked_agents = {
        agent: data["conditional_pick_rate"]
        for agent, data in stats.items()
    }

    return get_highest_pickrate_agents(
        map, n, ranked_agents
    )


# COMPARE PAGE FUNCTIONS ======



# FOR TESTING ONLY ==========
def main():
    print(get_suggestions(["yoru", "harbor"], "abyss"))
    print("======")
    # print(get_suggestions(["cypher"], "lotus"))
    # print("======")
    # print(get_suggestions([], "sunset"))

if __name__ == "__main__":
    main()