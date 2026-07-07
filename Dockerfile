# Wspólny obraz dla adapterów Python. Konkretny framework wybiera build-arg PIP_SPEC,
# a moduł do uruchomienia — ADAPTER. Jeden plik zamiast 5 prawie identycznych.
FROM python:3.12-slim

# uv jako installer. Docelowo pinować do wersji (reguła ci-supply-chain); offline nie
# pinuję wersji, której nie mogę zweryfikować — do domknięcia po pierwszym resolve.
RUN pip install --no-cache-dir uv

WORKDIR /app

ARG PIP_SPEC
# 7-dniowa kwarantanna zależności — sliding window liczony w momencie builda.
# Nic młodszego niż 7 dni nie wejdzie. Reguła: python "Package quarantine" / ci-supply-chain.
RUN uv pip install --system --exclude-newer \
    "$(python -c 'import datetime; print((datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"))')" \
    ${PIP_SPEC}

COPY case/ ./case/
COPY runner/ ./runner/
COPY adapters/ ./adapters/

ARG ADAPTER
ENV ADAPTER=${ADAPTER}
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
CMD python -m adapters.$ADAPTER.adapter
