"""Create an assigned private GitHub issue when a workflow fails or for an alert test."""
import json
import os
import subprocess


def main():
    repository = os.environ['GITHUB_REPOSITORY']
    run_id = os.environ['GITHUB_RUN_ID']
    owner = repository.split('/')[0]
    mode = os.environ.get('ALERT_MODE', 'failure')
    body = ('Investor primer ' + mode + ' alert.\n\nWorkflow run: https://github.com/' + repository +
            '/actions/runs/' + run_id + '\n\nInspect retained logs, evidence and budget before rerunning. '
            'This issue verifies alert creation, not receipt of email or push notifications.')
    payload = {'title': '[Investor primer] ' + mode + ' — run ' + run_id,
               'body': body, 'assignees': [owner]}
    result = subprocess.run(['gh', 'api', '--method', 'POST', 'repos/' + repository + '/issues', '--input', '-'],
                            input=json.dumps(payload).encode(), capture_output=True, check=True)
    issue = json.loads(result.stdout)
    print(json.dumps({'alert_created': True, 'issue_number': issue['number'], 'url': issue['html_url']}))


if __name__ == '__main__':
    main()