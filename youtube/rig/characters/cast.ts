// Reusable cast. Every episode draws its characters from here so the channel keeps
// one visual identity. Add new supporting characters by copying an entry.

export type HairStyle = 'none' | 'spiky' | 'bob' | 'bun' | 'afro' | 'buzz' | 'ponytail' | 'slick' | 'curly' | 'long';
export type TopKind = 'hoodie' | 'tshirt' | 'jacket' | 'labcoat' | 'suit' | 'sweater' | 'cardigan';
export type Accessory = 'headphones' | 'glasses' | 'sunglasses' | 'tie' | 'cap' | 'earpiece' | 'badge' | 'backpack' | 'beard';

export type CharacterStyle = {
  name: string;
  hero?: boolean; // black oval head with white cartoon eyes
  skin: string;
  head: {rx: number; ry: number};
  hair?: {style: HairStyle; color: string};
  top: {kind: TopKind; color: string; inner?: string; accent?: string};
  pants: string;
  shoes: {color: string; accent: string};
  acc?: Accessory[];
  height?: number; // multiplier
  build?: number; // torso width multiplier
  capColor?: string;
};

export const OUTLINE = '#15141a';


// Human Limits cast: real-world people for true survival stories (no cartoon hero).
export const CAST: Record<string, CharacterStyle> = {
  sailor: {name: 'Sailor', skin: '#e9bf9c', head: {rx: 48, ry: 55}, hair: {style: 'buzz', color: '#3b2a1e'},
    top: {kind: 'sweater', color: '#22324f', accent: '#e9edf3'}, pants: '#1b2233', shoes: {color: '#1a1a1e', accent: '#1a1a1e'}, acc: ['cap'], capColor: '#e9edf2'},
  officer: {name: 'Officer', skin: '#e3b590', head: {rx: 48, ry: 56}, hair: {style: 'slick', color: '#2a1e16'},
    top: {kind: 'suit', color: '#1d2a44', inner: '#eef1f5', accent: '#d6b24a'}, pants: '#18202f', shoes: {color: '#111114', accent: '#111114'}, acc: ['tie']},
  diver: {name: 'Diver', skin: '#d9a982', head: {rx: 50, ry: 56}, hair: {style: 'buzz', color: '#1e1610'},
    top: {kind: 'jacket', color: '#2b2f35', inner: '#3d434b', accent: '#e0a43a'}, pants: '#23262b', shoes: {color: '#14161a', accent: '#e0a43a'}, build: 1.1},
  climber: {name: 'Climber', skin: '#e8b996', head: {rx: 48, ry: 55}, hair: {style: 'curly', color: '#4a3020'},
    top: {kind: 'jacket', color: '#c8402f', inner: '#2a2a30', accent: '#f2c14e'}, pants: '#2b3140', shoes: {color: '#3a3030', accent: '#f2c14e'}, acc: ['backpack', 'beard']},
  miner: {name: 'Miner', skin: '#c98f68', head: {rx: 50, ry: 56}, hair: {style: 'buzz', color: '#221812'},
    top: {kind: 'jacket', color: '#e07a1f', inner: '#3a3a3e', accent: '#d9dde2'}, pants: '#2e3442', shoes: {color: '#2a221c', accent: '#2a221c'}, acc: ['cap'], capColor: '#f2c230'},
  pilot: {name: 'Pilot', skin: '#efc6a4', head: {rx: 47, ry: 55}, hair: {style: 'ponytail', color: '#6a4426'},
    top: {kind: 'jacket', color: '#6b4a2e', inner: '#e6dccb', accent: '#c9a35a'}, pants: '#3a3630', shoes: {color: '#2a201a', accent: '#2a201a'}},
  rescuer: {name: 'Rescuer', skin: '#8d5a3b', head: {rx: 50, ry: 56}, hair: {style: 'buzz', color: '#140e0a'},
    top: {kind: 'jacket', color: '#f2c230', inner: '#2b2b30', accent: '#e8e8ea'}, pants: '#2a3242', shoes: {color: '#1a1a1e', accent: '#1a1a1e'}, acc: ['cap'], capColor: '#2a3242'},
  explorer: {name: 'Explorer', skin: '#e6b892', head: {rx: 49, ry: 56}, hair: {style: 'slick', color: '#5a3a22'},
    top: {kind: 'jacket', color: '#7c6a52', inner: '#d8cdb8', accent: '#3a3226'}, pants: '#4a4236', shoes: {color: '#2e241c', accent: '#2e241c'}, acc: ['beard']},
  woman: {name: 'Survivor', skin: '#e9c0a0', head: {rx: 46, ry: 54}, hair: {style: 'long', color: '#2e1d14'},
    top: {kind: 'sweater', color: '#5b6f8a', accent: '#d9dde2'}, pants: '#2f3442', shoes: {color: '#2a2228', accent: '#2a2228'}},
  teen: {name: 'Teen', skin: '#b67a52', head: {rx: 47, ry: 53}, hair: {style: 'spiky', color: '#1a120c'},
    top: {kind: 'tshirt', color: '#3f7f5f', accent: '#f2f2f2'}, pants: '#2c3a55', shoes: {color: '#e8e8ea', accent: '#c8402f'}, height: 0.9},
  child: {name: 'Child', skin: '#f0c6a6', head: {rx: 46, ry: 50}, hair: {style: 'bob', color: '#a0662e'},
    top: {kind: 'tshirt', color: '#d9534f', accent: '#f2f2f2'}, pants: '#3b5b8f', shoes: {color: '#f2f2f2', accent: '#d9534f'}, height: 0.65},
  astronaut: {name: 'Astronaut', skin: '#e6b994', head: {rx: 48, ry: 55}, hair: {style: 'buzz', color: '#3a2a1e'},
    top: {kind: 'jacket', color: '#e9ecef', inner: '#b8c0c8', accent: '#3a6fc4'}, pants: '#d6dbe0', shoes: {color: '#c8ced4', accent: '#3a6fc4'}, acc: ['badge'], build: 1.1},
};
