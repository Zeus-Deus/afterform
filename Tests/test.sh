#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p Saved/Lab
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public Tests/DynamicsTest.cpp -o Saved/Lab/TestDynamics
Saved/Lab/TestDynamics
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public Tests/NeuralTest.cpp -o Saved/Lab/TestNeural
Saved/Lab/TestNeural Tests/inference_check.txt
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public Tests/ContactTest.cpp -o Saved/Lab/TestContact
Saved/Lab/TestContact
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public Tests/LoadTest.cpp -o Saved/Lab/TestLoad
Saved/Lab/TestLoad
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public Tests/FoldTest.cpp -o Saved/Lab/TestFold
Saved/Lab/TestFold
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Wshadow -Werror -IPlugins/AfterformDynamics/Source/AfterformDynamics/Public Tests/ModalTest.cpp -o Saved/Lab/TestModal
Saved/Lab/TestModal
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -ISource/Afterform Tests/ReturnTest.cpp -o Saved/Lab/TestReturn
Saved/Lab/TestReturn
${CXX:-clang++} -std=c++20 -O2 -Wall -Wextra -Werror -IPlugins/AfterformCore/Source/AfterformCore/Public \
    -IPlugins/AfterformCloth/Source/AfterformCloth/Public Tests/Shore/CordContact.cpp -o Saved/Lab/TestCordContact
Saved/Lab/TestCordContact
