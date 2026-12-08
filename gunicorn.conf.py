import os
workers = 1
threads = int(os.environ.get('WEB_THREADS','4'))
bind = '0.0.0.0:3000'
accesslog = '-'

def post_worker_init(worker):
 from app import start_background_tasks
 start_background_tasks()
