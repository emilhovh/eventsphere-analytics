FROM postgres:16-alpine

# Copy PostgreSQL authentication config
COPY pg_hba.conf /pg_hba.conf

# Copy custom entrypoint script
COPY docker-entrypoint.sh /custom-entrypoint.sh
RUN chmod +x /custom-entrypoint.sh

# Set environment and entrypoint
ENV PGDATA=/var/lib/postgresql/data
ENTRYPOINT ["/custom-entrypoint.sh"]
CMD ["postgres"]
