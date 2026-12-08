# Image for the new production server:
# frappe/erpnext:v16.62.0 (ERPNext 16.62.0 + Frappe 16.63.1, Python 3.14.10) + HRMS v16.60.2 (81ab63c) + custom apps.
# Build context must be the repository root.
ARG ERPNEXT_VERSION=v16.62.0
# Official frappe/erpnext tags are rebuilt in place with the newest Frappe of the series
# (v16.61.0 moved from Frappe 16.61.0 to 16.62.0), so the base is pinned by digest.
# With a digest set, Docker ignores the tag; change both together.
ARG ERPNEXT_DIGEST=sha256:36f2f14e216052df3f6e028c2295739640e76a7361d5a490f4c80c638487d888
# FRAPPE_VERSION is not a build input. CI checks the built image against it.
ARG FRAPPE_VERSION=v16.63.1
FROM frappe/erpnext:${ERPNEXT_VERSION}@${ERPNEXT_DIGEST}

ARG HRMS_VERSION=v16.60.2

USER root
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    fonts-noto-cjk \
    fonts-khmeros \
 && if ! command -v node >/dev/null 2>&1 || ! command -v yarn >/dev/null 2>&1; then \
      apt-get install -y --no-install-recommends curl ca-certificates gnupg \
      && curl -fsSL https://deb.nodesource.com/setup_24.x | bash - \
      && apt-get install -y --no-install-recommends nodejs \
      && npm install -g yarn; \
    fi \
 && rm -rf /var/lib/apt/lists/*

USER frappe
WORKDIR /home/frappe/frappe-bench

# In frappe/erpnext, /home/frappe/frappe-bench/sites is a VOLUME, so any files written
# under sites/ during a RUN instruction disappear at the end of that RUN.
# Seed sites/assets from /home/frappe/frappe-bench/assets first so frappe/erpnext entries
# in assets.json are preserved, build hrms in the same RUN, and copy back to assets/.
RUN mkdir -p sites/assets \
 && ls -1 apps > sites/apps.txt \
 && cp -a assets/. sites/assets/ \
 && bench get-app --branch "${HRMS_VERSION}" --skip-assets https://github.com/frappe/hrms \
 && (grep -qxF "hrms" sites/apps.txt || echo "hrms" >> sites/apps.txt) \
 && bench build --app hrms \
 && mkdir -p apps/hrms/hrms/public/dist \
 && cp -rn sites/assets/hrms/dist/. apps/hrms/hrms/public/dist/ 2>/dev/null || true \
 && rm -rf assets \
 && cp -a sites/assets assets \
 && rm -rf assets/hrms \
 && ln -s /home/frappe/frappe-bench/apps/hrms/hrms/public assets/hrms \
 && python3 -c 'import json, os; p="/home/frappe/frappe-bench/assets/assets.json"; d=json.load(open(p)); assert len(d)>=61, f"unexpected assets count: {len(d)}"; missing=[k for k,v in d.items() if isinstance(v,str) and v.startswith("/assets/") and not os.path.exists("/home/frappe/frappe-bench/"+v.lstrip("/"))]; assert not missing, f"missing asset files: {missing[:5]}"; assert os.path.exists("/home/frappe/frappe-bench/assets/hrms/images/frappe-hr-logo.svg"); print("verified assets entries:", len(d))'

COPY --chown=frappe:0 apps/knitwear_qc /home/frappe/frappe-bench/apps/knitwear_qc
COPY --chown=frappe:0 apps/knitwear_shipping /home/frappe/frappe-bench/apps/knitwear_shipping
COPY --chown=frappe:0 apps/knitwear_piece_rate /home/frappe/frappe-bench/apps/knitwear_piece_rate
COPY --chown=frappe:0 apps/completion /home/frappe/frappe-bench/apps/completion
COPY --chown=frappe:0 apps/accessories_management /home/frappe/frappe-bench/apps/accessories_management
COPY --chown=frappe:0 apps/yarn_management /home/frappe/frappe-bench/apps/yarn_management
COPY --chown=frappe:0 apps/worker_grievance /home/frappe/frappe-bench/apps/worker_grievance
COPY --chown=frappe:0 apps/garment_measurement /home/frappe/frappe-bench/apps/garment_measurement
COPY --chown=frappe:0 apps/transit_warehouse /home/frappe/frappe-bench/apps/transit_warehouse

RUN ./env/bin/pip install --no-deps -e apps/knitwear_qc -e apps/knitwear_shipping -e apps/knitwear_piece_rate -e apps/completion -e apps/accessories_management -e apps/yarn_management -e apps/worker_grievance -e apps/garment_measurement -e apps/transit_warehouse \
 && ln -sfn /home/frappe/frappe-bench/apps/knitwear_qc/knitwear_qc/public /home/frappe/frappe-bench/assets/knitwear_qc \
 && ln -sfn /home/frappe/frappe-bench/apps/knitwear_shipping/knitwear_shipping/public /home/frappe/frappe-bench/assets/knitwear_shipping \
 && ln -sfn /home/frappe/frappe-bench/apps/knitwear_piece_rate/knitwear_piece_rate/public /home/frappe/frappe-bench/assets/knitwear_piece_rate \
 && ln -sfn /home/frappe/frappe-bench/apps/completion/completion/public /home/frappe/frappe-bench/assets/completion \
 && ln -sfn /home/frappe/frappe-bench/apps/accessories_management/accessories_management/public /home/frappe/frappe-bench/assets/accessories_management \
 && ln -sfn /home/frappe/frappe-bench/apps/yarn_management/yarn_management/public /home/frappe/frappe-bench/assets/yarn_management \
 && ln -sfn /home/frappe/frappe-bench/apps/worker_grievance/worker_grievance/public /home/frappe/frappe-bench/assets/worker_grievance \
 && ln -sfn /home/frappe/frappe-bench/apps/garment_measurement/garment_measurement/public /home/frappe/frappe-bench/assets/garment_measurement \
 && ln -sfn /home/frappe/frappe-bench/apps/transit_warehouse/transit_warehouse/public /home/frappe/frappe-bench/assets/transit_warehouse

USER root
# Keep the external host distinct from the Frappe site name in Socket.IO requests.
RUN sed -i '1i map $http_origin $frappe_socket_origin { default $http_origin; "" $proxy_x_forwarded_proto://$host; }' /templates/nginx/frappe.conf.template \
 && sed -i 's@proxy_set_header Origin [^;]*;@proxy_set_header Origin $frappe_socket_origin;@' /templates/nginx/frappe.conf.template
USER frappe
