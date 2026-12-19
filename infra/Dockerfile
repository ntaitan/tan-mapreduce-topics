FROM eclipse-temurin:11-jdk-jammy
RUN apt-get -o Acquire::Retries=4 update && apt-get -o Acquire::Retries=4 install -y --no-install-recommends \
    python3 python3-venv curl procps hostname ca-certificates gzip tar bash coreutils \
    && rm -rf /var/lib/apt/lists/*

# Apache Hadoop 3.3.6, verified against the published SHA-512 checksum.
RUN set -eu; cd /tmp; pkg=hadoop-3.3.6.tar.gz; \
    curl -fSL --retry 6 --connect-timeout 30 "https://archive.apache.org/dist/hadoop/common/hadoop-3.3.6/$pkg" -o "$pkg"; \
    hash=de3eaca2e0517e4b569a88b63c89fae19cb8ac6c01ff990f1ff8f0cc0f3128c8e8a23db01577ca562a0e0bb1b4a3889f8c74384e609cd55e537aada3dcaa9f8a; \
    echo "$hash  $pkg" | sha512sum -c -; \
    tar -xzf "$pkg" -C /opt; mv /opt/hadoop-3.3.6 /opt/hadoop; rm "$pkg"
ENV HADOOP_HOME=/opt/hadoop HADOOP_CONF_DIR=/opt/hadoop/etc/hadoop \
    HADOOP_MAPRED_HOME=/opt/hadoop HADOOP_YARN_HOME=/opt/hadoop \
    HADOOP_COMMON_HOME=/opt/hadoop HADOOP_HDFS_HOME=/opt/hadoop
ENV PATH=/opt/tools/bin:/opt/hadoop/bin:/opt/hadoop/sbin:$PATH
COPY requirements.txt /tmp/deps.txt
RUN python3 -m venv /opt/tools && /opt/tools/bin/pip install --timeout 240 --retries 10 --no-cache-dir -r /tmp/deps.txt \
    && /opt/tools/bin/pip check && /opt/tools/bin/python -c 'import sklearn,numpy,scipy,matplotlib'
RUN useradd -m -s /bin/bash tan && mkdir -p /home/tan/store/name /home/tan/store/data /opt/hadoop/logs /study \
    && chown -R tan:tan /home/tan/store /opt/hadoop/logs /study
WORKDIR /study
USER tan
RUN hadoop version && test -f /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.3.6.jar
CMD ["hadoop","version"]
