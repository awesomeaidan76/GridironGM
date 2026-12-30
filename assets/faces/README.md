Player face art from [facesjs](https://github.com/zengm-games/facesjs) 5.0.4, Copyright (c) the facesjs
authors, used under the Apache License 2.0 (`LICENSE.txt`).

Changes made for Gridiron GM: only the features the game uses were kept (football jerseys, no hats or joke
features), and they were packed into `parts.json` as `{feature: {name: [svg, [x0, y0, x1, y1]]}}`, where the
box is the drawn area of the shape. The code that puts a face together is our own (`faces.py`).
