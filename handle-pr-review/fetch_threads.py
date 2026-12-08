#!/usr/bin/env python3
import json
import subprocess
import sys

QUERY = """
query($owner: String!, $repo: String!, $pr: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $pr) {
      reviewThreads(first: 100) {
        nodes {
          isResolved
          path
          line
          comments(first: 50) {
            nodes { databaseId author { login __typename } body }
          }
          lastComment: comments(last: 1) {
            nodes { author { login __typename } }
          }
        }
      }
    }
  }
}
"""


def is_bot(author):
    return author.get("__typename") == "Bot"


def is_claude(author):
    return is_bot(author) and author.get("login") == "claude"


GRAPHQL_BLOCKED = "GraphQL is not available"


def gh_json(*args):
    result = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def fetch_review_thread_nodes(pr, repo):
    # gh fills in {owner}/{repo} from the current checkout when no repo is given.
    owner, name = repo.split("/", 1) if repo else ("{owner}", "{repo}")
    try:
        data = gh_json(
            "api",
            "graphql",
            "-F",
            f"owner={owner}",
            "-F",
            f"repo={name}",
            "-F",
            f"pr={pr}",
            "-f",
            f"query={QUERY}",
        )["data"]
    except subprocess.CalledProcessError as error:
        if GRAPHQL_BLOCKED not in (error.stderr or ""):
            raise
        return fetch_cloud_thread_nodes(pr, f"{owner}/{name}")
    return data["repository"]["pullRequest"]["reviewThreads"]["nodes"]


def rest_author(user):
    # REST logins of apps end in "[bot]"; GraphQL's don't.
    if not user:
        return None
    typename = "Bot" if user.get("type") == "Bot" else "User"
    return {"login": user["login"].removesuffix("[bot]"), "__typename": typename}


def fetch_cloud_thread_nodes(pr, repo):
    """Review threads from the cloud-only route, shaped like the GraphQL nodes."""
    threads = gh_json("api", f"repos/{repo}/pulls/{pr}/ccr/review_threads")
    pages = gh_json(
        "api", "--paginate", "--slurp", f"repos/{repo}/pulls/{pr}/comments?per_page=100"
    )
    comments = {c["id"]: c for page in pages for c in page}
    nodes = []
    for thread in threads:
        thread_comments = sorted(
            (comments[i] for i in thread["comment_ids"] if i in comments),
            key=lambda c: (c["created_at"], c["id"]),
        )
        formatted = [
            {"databaseId": c["id"], "author": rest_author(c["user"]), "body": c["body"]}
            for c in thread_comments
        ]
        if not formatted:
            continue
        nodes.append(
            {
                "isResolved": thread["resolved"],
                "path": thread["path"],
                "line": thread["line"],
                "comments": {"nodes": formatted},
                "lastComment": {"nodes": [{"author": formatted[-1]["author"]}]},
            }
        )
    return nodes


def format_comment(comment):
    # Deleted accounts come back as a null author.
    author = comment["author"] or {}
    return {
        "id": comment["databaseId"],
        "author": author.get("login"),
        "bot": is_bot(author) and not is_claude(author),
        "body": comment["body"],
    }


def format_thread(thread, last):
    return {
        "path": thread["path"],
        "line": thread["line"],
        "last": {"author": last.get("login"), "bot": is_bot(last)},
        "comments": [format_comment(c) for c in thread["comments"]["nodes"]],
    }


def threads_to_handle(threads):
    for thread in threads:
        if thread["isResolved"]:
            continue
        last = thread["lastComment"]["nodes"][0]["author"] or {}
        if is_claude(last):
            continue
        yield format_thread(thread, last)


if __name__ == "__main__":
    pr = sys.argv[1]
    repo = sys.argv[2] if len(sys.argv) > 2 else ""
    json.dump(list(threads_to_handle(fetch_review_thread_nodes(pr, repo))), sys.stdout)
    print()
