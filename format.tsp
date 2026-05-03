namespace SelectNotebook;

model CPU {
    name: string;

    @doc("higher is better")
    mark: numeric;

    @doc("lower is better")
    rank: numeric;

    @doc("higher is better")
    value: numeric;

    priceUsd: numeric;
}

model GPU {
    name: string;

    @doc("higher is better")
    passmarkG3dMark: numeric;

    @doc("lower is better")
    rank: numeric;

    @doc("higher is better")
    value: numeric;

    priceUsd: numeric;
}

model Notebook {
    sku: numeric;
    name: string;

    specialPrice?: numeric;
    price: numeric;

    url: string;
    imageCover: string;

    rating: numeric;

    reviews: numeric;
}