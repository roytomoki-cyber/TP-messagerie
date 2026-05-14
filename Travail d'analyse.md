## Travail d'analyse

### 1. En quoi HTTP convient-il bien à cette application ?

HTTP suit un modèle requête → réponse où le client demande et le serveur répond. C'est parfait pour toutes les actions où l'utilisateur déclenche une opération ponctuelle comme :

- envoyer un message,
- consulter sa boîte de réception au moment où l'on ouvre l'application,
- marquer un message comme lu,
- lire le détail d'un message.

Dans tous ces cas, c'est l'utilisateur qui initie l'échange. HTTP est aussi sans état (chaque requête est indépendante), ce qui simplifie énormément le serveur xar il n'y a alors pas de connexion à maintenir, pas de gestion de session côté réseau et il est possible de multiplier les serveurs derrière un load-balancer sans difficulté.

### 2. Quelles limites apparaissent pour une messagerie « vivante » ?

Le modèle requête → réponse devient gênant dès qe l'on veut que le serveur prévienne le client de quelque chose, car en HTTP, le serveur ne peut jamais parler en premier. On peut citer les exemples suivants : 

- Réception d'un nouveau message : si Bob est connecté et qu'Alice lui envoie un message, Bob ne le saura pas tant qu'il ne redemande pas sa boîte de réception. Il faudrait qu'il actualise toutes les X secondes, ce qui gaspille des ressources : des centaines de requêtes pour rien quand il n'y a aucun nouveau message.
- Mise à jour de l'interface : il est impossible d'afficher en direct une notification comme « nouveau message reçu » sans rafraîchir la page ou actualiser de manière répétée.
- Statut de lecture : si Alice veut savoir que'lon a lu son message (comme dans WhatsApp avec les coches bleues), elle est obligée elle aussi de redemander l'info en boucle.
- Présence en ligne : impossible de savoir si l'autre est connecté sans interroger le serveur en permanence.

### 3. Quelle solution introduire ensuite ?

Une évolution naturelle est l'usage des WebSockets. Contrairement à HTTP, une WebSocket est une connexion ouverte en permanence entre le client et le serveur, dans laquelle les deux côtés peuvent envoyer des données à n'importe quel moment. Le serveur peut donc pousser un nouveau message dès qu'il arrive, sans que le client ait à le demander.

Ici, cela permettrait d'afficher instantanément un nouveau message reçu, de notifier en temps réel le statut « lu », d'indiquer la présence en ligne ou la frappe en cours (« est en train d'écrire… »), ou bien encore de supprimer le polling (actualiser de manière répétée) et donc d'économiser énormément de requêtes.

FastAPI gère nativement les WebSockets, ce qui rendrait cette transition relativement simple à partir du code existant : on garderait toutes les routes HTTP pour les actions ponctuelles, et on ajouterait un point d'entrée WebSocket pour les notifications en direct.
