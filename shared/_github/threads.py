"""Review threads: fetched over GraphQL locally and the cloud route in cloud sessions."""

from .client import OpsError, api, api_list, fields, in_cloud, repo_path

THREADS_QUERY = """
query($owner: String!, $repo: String!, $pr: Int!) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $pr) {
      reviewThreads(first: 100) {
        nodes {
          isResolved
          path
          line
          comments(first: 100) {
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


def commenter(login, is_bot):
    """A comment's author; REST logins of apps end in "[bot]", GraphQL's don't."""
    return {"login": login.removesuffix("[bot]"), "bot": is_bot} if login else None


def is_claude(who):
    """Whether an author is the Claude app."""
    return bool(who) and who["bot"] and who["login"] == "claude"


def thread(resolved, path, line, comments, last):
    """A review thread; `last` is its last reply's author, `comments` may stop short."""
    return {
        "resolved": resolved,
        "path": path,
        "line": line,
        "comments": comments,
        "last": last,
    }


def comment(comment_id, who, body):
    """A thread comment."""
    return {"id": comment_id, "author": who, "body": body}


def graphql_commenter(author):
    """The author of a GraphQL comment node."""
    author = author or {}
    return commenter(author.get("login"), author.get("__typename") == "Bot")


def graphql_threads(number, repo):
    """A PR's review threads, from GraphQL."""
    owner, name = repo.split("/", 1) if repo else ("{owner}", "{repo}")
    data = api(
        "graphql",
        "-F",
        f"owner={owner}",
        "-F",
        f"repo={name}",
        "-F",
        f"pr={number}",
        "-f",
        f"query={THREADS_QUERY}",
    )
    pr = data["data"]["repository"]["pullRequest"]
    if pr is None:
        raise OpsError(f"no PR #{number}")
    return [
        thread(
            t["isResolved"],
            t["path"],
            t["line"],
            [
                comment(c["databaseId"], graphql_commenter(c["author"]), c["body"])
                for c in t["comments"]["nodes"]
            ],
            graphql_commenter(t["lastComment"]["nodes"][-1]["author"])
            if t["lastComment"]["nodes"]
            else None,
        )
        for t in pr["reviewThreads"]["nodes"]
    ]


def cloud_threads(number, repo):
    """A PR's review threads, from the cloud session's REST route."""
    path = f"{repo_path(repo)}/pulls/{number}"
    by_id = {c["id"]: c for c in api_list(f"{path}/comments?per_page=100")}
    threads = []
    for t in api(f"{path}/ccr/review_threads"):
        found = sorted(
            (by_id[i] for i in t["comment_ids"] if i in by_id),
            key=lambda c: (c["created_at"], c["id"]),
        )
        comments = [
            comment(
                c["id"],
                commenter(
                    (c["user"] or {}).get("login"),
                    (c["user"] or {}).get("type") == "Bot",
                ),
                c["body"],
            )
            for c in found
        ]
        last = comments[-1]["author"] if comments else None
        threads.append(thread(t["resolved"], t["path"], t["line"], comments, last))
    return threads


def needs_reply(t):
    """Whether a thread is unresolved and its last reply isn't from Claude."""
    return not t["resolved"] and bool(t["comments"]) and not is_claude(t["last"])


def thread_output(t):
    """A thread as the `threads` command prints it."""
    last = t["last"] or {}
    return {
        "path": t["path"],
        "line": t["line"],
        "last": {"author": last.get("login"), "bot": last.get("bot", False)},
        "comments": [
            {
                "id": c["id"],
                "author": (c["author"] or {}).get("login"),
                "bot": bool(c["author"])
                and c["author"]["bot"]
                and not is_claude(c["author"]),
                "body": c["body"],
            }
            for c in t["comments"]
        ],
    }


def review_threads(number: int, *, repo=None):
    """A PR's unresolved review threads whose last reply isn't from Claude."""
    fetch = cloud_threads if in_cloud() else graphql_threads
    return [thread_output(t) for t in fetch(number, repo) if needs_reply(t)]


def reply(number: int, comment_id: int, *, body, repo=None) -> None:
    """Reply in the review thread that starts with the comment."""
    path = f"{repo_path(repo)}/pulls/{number}/comments/{comment_id}/replies"
    api(path, *fields(body=body))
